"""Conservative capability policy for built-in local execution profiles.

Profile validation is not attestation of the installed provider binary.
Custom adapters require a separately trusted integration.
"""
from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class ExecutionCapabilities:
    repository_read: bool
    repository_write: bool
    tools: bool
    enforcement: str

    def to_dict(self):
        return dict(vars(self))


def validate_profile(profile, request):
    argv = profile.argv
    if not request.policy.read_only:
        if profile.name != "codex":
            raise ValueError("writable provider lacks a supported restricted execution profile")
    if profile.name == "codex":
        expected = "read-only" if request.policy.read_only else "workspace-write"
        prefix = ("codex", "exec", "--json", "--ephemeral", "--sandbox", expected)
        tail = argv[len(prefix):]
        if request.policy.read_only and tail[:1] == ("--skip-git-repo-check",):
            tail = tail[1:]
        if argv[:len(prefix)] != prefix or not (
            tail == ("-",) or
            (len(tail) == 3 and tail[0] == "--model" and
             re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", tail[1]) and tail[2] == "-")
        ):
            raise ValueError("unsupported Codex capability profile")
        if profile.environment:
            raise ValueError("built-in execution profiles cannot override environment")
        return ExecutionCapabilities(True, not request.policy.read_only, True, "provider-configured-sandbox")
    if profile.name == "claude":
        prefix = ("claude", "-p", "--output-format", "stream-json", "--verbose")
        tail = argv[len(prefix):]
        if argv[:len(prefix)] != prefix or not (
            tail == ("--tools=",) or
            (len(tail) == 3 and tail[0] == "--model" and
             re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", tail[1]) and tail[2] == "--tools=")
        ):
            raise ValueError("unsupported Claude capability profile")
        if profile.environment:
            raise ValueError("built-in execution profiles cannot override environment")
        return ExecutionCapabilities(False, False, False, "provider-configured-tools-disabled")
    raise ValueError("unsupported provider capability profile")
