"""Local specification baselines stored in managed runtime state."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .specification import parse_markdown_spec, specification_digest


def baseline(root: Path, feature: Path, *, register: bool = False) -> str:
    root = root.resolve()
    feature = feature.resolve()
    if not feature.is_relative_to(root):
        raise ValueError("feature must be inside repository")
    spec = feature / "02-spec.md"
    if spec.is_symlink():
        raise ValueError("symbolic specification is not allowed")
    document = parse_markdown_spec(spec.read_text(encoding="utf-8"))
    digest = specification_digest(document)
    key = feature.relative_to(root).as_posix()
    db = root / ".specjam" / "runs" / "baselines.sqlite3"
    if not register and not db.is_file():
        raise ValueError("no registered specification baseline")
    db.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db) as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS baseline (feature TEXT PRIMARY KEY, digest TEXT NOT NULL, document TEXT NOT NULL)")
        if register:
            cursor = connection.execute("INSERT OR IGNORE INTO baseline VALUES (?, ?, ?)",
                               (key, digest, json.dumps(document, sort_keys=True)))
            if cursor.rowcount == 1:
                _capture_base(connection, root, key)
        row = connection.execute("SELECT digest, document FROM baseline WHERE feature = ?", (key,)).fetchone()
        if row is None or row[0] != digest or specification_digest(json.loads(row[1])) != digest:
            raise ValueError("specification differs from registered baseline")
    return digest


def revise_baseline(root: Path, feature: Path, expected: str, reason: str) -> dict:
    """Explicit compare-and-swap revision; local audit, not authenticated approval."""
    from datetime import datetime, timezone
    if not reason.strip():
        raise ValueError("revision reason is required")
    root, feature = root.resolve(), feature.resolve()
    if not feature.is_relative_to(root):
        raise ValueError("feature must be inside repository")
    spec = feature / "02-spec.md"
    if spec.is_symlink() or not spec.is_file():
        raise ValueError("specification must be a regular artifact")
    document = parse_markdown_spec(spec.read_text(encoding="utf-8"))
    digest = specification_digest(document)
    key = feature.relative_to(root).as_posix()
    db = root / ".specjam" / "runs" / "baselines.sqlite3"
    if not db.is_file():
        raise ValueError("no registered specification baseline")
    with sqlite3.connect(db) as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT digest, document FROM baseline WHERE feature = ?", (key,)).fetchone()
        if row is None or row[0] != expected:
            raise ValueError("baseline revision conflict")
        previous = json.loads(row[1])
        if specification_digest(previous) != expected:
            raise ValueError("stored baseline integrity failure")
        if previous["feature_id"] != document["feature_id"]:
            raise ValueError("feature identity cannot change")
        if digest == expected:
            raise ValueError("specification is unchanged")
        connection.execute("CREATE TABLE IF NOT EXISTS revisions (feature TEXT, old_digest TEXT, new_digest TEXT, old_document TEXT, reason TEXT, recorded_at TEXT)")
        connection.execute("INSERT INTO revisions VALUES (?, ?, ?, ?, ?, ?)",
                           (key, expected, digest, row[1], reason.strip(), datetime.now(timezone.utc).isoformat()))
        connection.execute("UPDATE baseline SET digest = ?, document = ? WHERE feature = ?",
                           (digest, json.dumps(document, sort_keys=True), key))
    return {"previous_sha256": expected, "specification_sha256": digest, "revalidation_required": True}


def _capture_base(connection: sqlite3.Connection, root: Path, key: str) -> None:
    """Capture HEAD once, not a caller-selected comparison commit."""
    import re
    import subprocess
    connection.execute("CREATE TABLE IF NOT EXISTS baseline_origin (feature TEXT PRIMARY KEY, commit_sha TEXT NOT NULL)")
    try:
        result = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                                capture_output=True, check=True, timeout=10, text=True)
        commit = result.stdout.strip()
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            return
    except (OSError, subprocess.SubprocessError):
        return
    connection.execute("INSERT OR IGNORE INTO baseline_origin VALUES (?, ?)", (key, commit))


def baseline_origin(root: Path, feature: Path) -> str | None:
    root, feature = root.resolve(), feature.resolve()
    if not feature.is_relative_to(root):
        raise ValueError("feature must be inside repository")
    db = root / ".specjam" / "runs" / "baselines.sqlite3"
    if not db.is_file():
        return None
    with sqlite3.connect(db) as connection:
        table = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='baseline_origin'").fetchone()
        if not table:
            return None
        row = connection.execute("SELECT commit_sha FROM baseline_origin WHERE feature = ?",
                                 (feature.relative_to(root).as_posix(),)).fetchone()
        return row[0] if row else None
