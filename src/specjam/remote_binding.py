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
