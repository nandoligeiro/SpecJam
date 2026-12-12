"""Local execution evidence fingerprints, not authenticated attestations."""
from __future__ import annotations

import hashlib
from pathlib import Path
from .audit_ledger import digest


def capture_evidence(execution_id, authorization, stdout, stderr):
    def fingerprint(path):
        path = Path(path)
        if path.is_symlink() or not path.is_file():
            raise ValueError("execution evidence must be a regular file")
        with path.open("rb") as handle:
            return hashlib.file_digest(handle, "sha256").hexdigest()
    body = {"execution_id": execution_id,
            "request_sha256": authorization["request_sha256"],
            "specification_sha256": authorization.get("specification_sha256"),
            "stdout_sha256": fingerprint(stdout), "stderr_sha256": fingerprint(stderr)}
    return {**body, "manifest_sha256": digest(body)}


def verify_evidence(manifest, execution_id, authorization, stdout, stderr):
    if manifest != capture_evidence(execution_id, authorization, stdout, stderr):
        raise ValueError("execution evidence provenance mismatch")
    return True
