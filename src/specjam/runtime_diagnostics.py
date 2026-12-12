"""Read-only operational inspection; never launch an agent or repair state."""
from __future__ import annotations

from contextlib import closing
from pathlib import Path
import importlib.util
import os
import shutil
import sqlite3


def inspect_runtime(root):
    from .audit_ledger import AuditLedger
    root = Path(root).resolve()
    workspace = root / ".specjam"
    state = workspace / "state/sessions.sqlite3"
    issues = []
    sessions = {"present": state.is_file(), "uncertain": 0, "writers": 0}
    if state.is_file():
        try:
            if state.is_symlink():
                raise ValueError("symlink")
            with closing(sqlite3.connect(state.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
                if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise ValueError("database integrity")
                sessions["uncertain"], sessions["writers"] = db.execute(
                    "SELECT COALESCE(SUM(dispatch_pending),0), COALESCE(SUM(writer),0) FROM sessions").fetchone()
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='external_writer'").fetchone():
                    row = db.execute("SELECT owner, kind FROM external_writer").fetchone()
                    if row:
                        sessions["writers"] += 1
                        sessions["external_writer"] = {"owner": row[0], "kind": row[1]}
            if sessions["uncertain"]:
                issues.append("uncertain_dispatch")
        except (OSError, sqlite3.Error, ValueError):
            issues.append("session_state_invalid")
    ledgers = []
    for path in sorted((workspace / "runs").glob("*.jsonl.sqlite3")):
        try:
            if path.is_symlink():
                raise ValueError("symlink")
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
                head = AuditLedger._verify(db)
            ledgers.append({"name": path.name, "valid": True, **head})
        except (OSError, sqlite3.Error, ValueError, TypeError):
            ledgers.append({"name": path.name, "valid": False})
            issues.append("audit_chain_invalid")
    signer = bool(os.environ.get("SPECJAM_TRUSTED_SIGNER"))
    commit = bool(os.environ.get("SPECJAM_APPROVAL_COMMIT"))
    if signer != commit:
        issues.append("approval_configuration_incomplete")
    return {"healthy": not issues, "issues": sorted(set(issues)), "sessions": sessions,
            "audit_ledgers": ledgers, "approval_configured": signer and commit,
            "providers": {"codex": {"installed": shutil.which("codex") is not None, "attested": False},
                          "claude": {"installed": shutil.which("claude") is not None, "attested": False},
                          "devin": {"dispatch_supported": False}},
            "telemetry_api_available": importlib.util.find_spec("opentelemetry") is not None}
