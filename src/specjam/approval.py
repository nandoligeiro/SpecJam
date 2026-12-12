"""Verify a Git-signed specification approval against an explicit trusted signer."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .specification import parse_markdown_spec, specification_digest


def verify_approval(root: Path, feature: Path, commit: str, signer: str) -> dict:
    """Verify signature and exact spec content; trust policy is supplied by operator."""
    root, feature = root.resolve(), feature.resolve()
    if not feature.is_relative_to(root):
        raise ValueError("feature must be inside repository")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("approval commit must be a full SHA")
    if not re.fullmatch(r"[0-9A-Fa-f]{40,64}", signer):
        raise ValueError("trusted signer must be a GPG fingerprint")
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], check=True,
                              capture_output=True, timeout=30).stdout
    try:
        git("verify-commit", commit)
        actual = git("show", "-s", "--format=%GF", commit).decode().strip()
        if actual.upper() != signer.upper():
            raise ValueError("approval signer is not trusted")
        path = (feature / "02-spec.md").relative_to(root).as_posix()
        committed = git("show", f"{commit}:{path}").decode("utf-8")
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("signed approval cannot be verified") from exc
    current = (feature / "02-spec.md").read_text(encoding="utf-8")
    digest = specification_digest(parse_markdown_spec(current))
    if specification_digest(parse_markdown_spec(committed)) != digest:
        raise ValueError("signed approval refers to a different specification")
    return {"commit": commit, "signer": actual, "specification_sha256": digest}


def enforce_operator_approval(root: Path, feature: Path, *, required: bool = False) -> dict | None:
    """Apply operator-provided trust policy, never a signer supplied by an agent request.

    Without configured trust roots this does not establish human approval.
    """
    import os
    signer = os.environ.get("SPECJAM_TRUSTED_SIGNER")
    commit = os.environ.get("SPECJAM_APPROVAL_COMMIT")
    if not signer and not commit:
        if required:
            raise ValueError("trusted signed approval required for writable execution")
        return None
    if not signer or not commit:
        raise ValueError("incomplete operator approval policy")
    return verify_approval(root, feature, commit, signer)
