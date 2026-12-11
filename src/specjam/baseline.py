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
            connection.execute("INSERT OR IGNORE INTO baseline VALUES (?, ?, ?)",
                               (key, digest, json.dumps(document, sort_keys=True)))
        row = connection.execute("SELECT digest FROM baseline WHERE feature = ?", (key,)).fetchone()
        if row is None or row[0] != digest:
            raise ValueError("specification differs from registered baseline")
    return digest
