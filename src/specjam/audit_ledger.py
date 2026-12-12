"""Hash-chained audit records with explicit externally retained checkpoints.

The chain detects accidental corruption and changes relative to a trusted
checkpoint. It cannot authenticate records against an attacker who controls
both the ledger and the checkpoint. Writers are serialized using SQLite.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


class AuditLedger:
    def __init__(self, path):
        self.path = Path(path)

    def _connect(self):
        if self.path.is_symlink():
            raise ValueError("symbolic audit ledger is not allowed")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=30)
        db.execute("CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, previous TEXT NOT NULL, payload TEXT NOT NULL, hash TEXT NOT NULL)")
        return db

    @staticmethod
    def _verify(db, checkpoint=None):
        previous = "0" * 64
        count = 0
        matched = checkpoint is None or checkpoint == {"sequence": 0, "sha256": previous}
        for seq, parent, payload, fingerprint in db.execute("SELECT seq, previous, payload, hash FROM events ORDER BY seq"):
            count += 1
            if seq != count or parent != previous or digest([seq, parent, json.loads(payload)]) != fingerprint:
                raise ValueError("audit chain integrity failure")
            previous = fingerprint
            if checkpoint == {"sequence": seq, "sha256": fingerprint}:
                matched = True
        if not matched:
            raise ValueError("trusted audit checkpoint mismatch")
        return {"sequence": count, "sha256": previous}

    def append(self, payload):
        from contextlib import closing
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            head = self._verify(db)
            seq = head["sequence"] + 1
            parent = head["sha256"]
            fingerprint = digest([seq, parent, payload])
            db.execute("INSERT INTO events VALUES (?, ?, ?, ?)",
                       (seq, parent, json.dumps(payload, sort_keys=True, allow_nan=False), fingerprint))
        return {"sequence": seq, "sha256": fingerprint}

    def verify(self, checkpoint=None):
        from contextlib import closing
        if checkpoint is not None and not self.path.is_file():
            raise ValueError("audit ledger missing")
        with closing(self._connect()) as db, db:
            return self._verify(db, checkpoint)
