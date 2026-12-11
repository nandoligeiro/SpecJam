"""Remote binding contract for independently trusted execution infrastructure."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Mapping, Callable


@dataclass(frozen=True)
class RemoteBinding:
    repository: str
    commit: str
    specification_sha256: str

    def __post_init__(self):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.repository):
            raise ValueError("invalid repository identity")
        if not re.fullmatch(r"[0-9a-f]{40}", self.commit):
            raise ValueError("invalid remote commit")
        if not re.fullmatch(r"[0-9a-f]{64}", self.specification_sha256):
            raise ValueError("invalid specification fingerprint")


def require_remote_binding(metadata: Mapping[str, object],
                           verifier: Callable[[RemoteBinding], bool] | None) -> RemoteBinding:
    if verifier is None:
        raise ValueError("remote Delivery BUILD requires a trusted remote baseline binding")
    binding = RemoteBinding(
        str(metadata.get("repository", "")),
        str(metadata.get("commit", "")),
        str(metadata.get("specification_sha256", "")),
    )
    if verifier(binding) is not True:
        raise ValueError("remote baseline binding rejected")
    return binding


def verify_local_checkout(root, binding: RemoteBinding, feature_dir: str) -> bool:
    """Verify exact committed specification in a local checkout; not remote attestation."""
    import subprocess
    from pathlib import Path
    from .specification import parse_markdown_spec, specification_digest
    root = Path(root).resolve()
    feature = (root / feature_dir).resolve()
    if not feature.is_relative_to(root):
        return False
    try:
        def git(*args):
            return subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                                  check=True, timeout=30).stdout.decode("utf-8").strip()
        if git("rev-parse", "HEAD") != binding.commit:
            return False
        remote = git("remote", "get-url", "origin")
        allowed = {f"https://github.com/{binding.repository}", f"https://github.com/{binding.repository}.git",
                   f"git@github.com:{binding.repository}.git", f"ssh://git@github.com/{binding.repository}.git"}
        if remote not in allowed:
            return False
        path = (feature / "02-spec.md").relative_to(root).as_posix()
        committed = git("show", f"{binding.commit}:{path}")
        return specification_digest(parse_markdown_spec(committed)) == binding.specification_sha256
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
