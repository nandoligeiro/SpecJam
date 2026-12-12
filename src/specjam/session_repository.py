"""Durable session state with transactional dispatch reservations."""
from __future__ import annotations

from contextlib import closing, contextmanager
import json
import sqlite3
from pathlib import Path
from uuid import uuid4


class SessionRepository:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, record TEXT NOT NULL, dispatch_pending INTEGER NOT NULL DEFAULT 0, writer INTEGER NOT NULL DEFAULT 0)")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS single_writer ON sessions(writer) WHERE writer=1")
            db.execute("CREATE TABLE IF NOT EXISTS reconciliation (id TEXT, external_id TEXT, reason TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS external_writer (slot INTEGER PRIMARY KEY CHECK(slot=1), owner TEXT NOT NULL, kind TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS managed_claims (id TEXT PRIMARY KEY)")

    @contextmanager
    def transaction(self):
        if self.path.is_symlink():
            raise ValueError("symbolic session repository is not allowed")
        with closing(sqlite3.connect(self.path, timeout=30)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def encode(record):
        from .execution import request_to_dict
        from .sanitization import ensure_safe_to_persist
        value = {"session_id": record.session_id, "request": request_to_dict(record.request),
                 "status": record.status.value, "harness_session_id": record.harness_session_id,
                 "attempt": record.attempt}
        ensure_safe_to_persist(value)
        return json.dumps(value, sort_keys=True, allow_nan=False)

    @staticmethod
    def decode(raw):
        from .execution import request_from_dict
        from .sessions import SessionRecord, SessionStatus
        value = json.loads(raw)
        return SessionRecord(value["session_id"], request_from_dict(value["request"]),
                             SessionStatus(value["status"]), value["harness_session_id"], value["attempt"])

    def create(self, request):
        from .sessions import SessionRecord
        record = SessionRecord(f"{request.run_id}:{request.increment_id}:{request.role}:{uuid4().hex}", request)
        with self.transaction() as db:
            db.execute("INSERT INTO sessions(id, record) VALUES (?, ?)", (record.session_id, self.encode(record)))
        return record

    def get(self, session_id):
        with self.transaction() as db:
            row = db.execute("SELECT record FROM sessions WHERE id=?", (session_id,)).fetchone()
            if row is None:
                raise KeyError(session_id)
            return self.decode(row[0])

    def all(self):
        with self.transaction() as db:
            return tuple(self.decode(row[0]) for row in db.execute("SELECT record FROM sessions ORDER BY rowid"))

    def reserve(self, previous):
        with self.transaction() as db:
            if not previous.request.policy.read_only and db.execute("SELECT 1 FROM external_writer").fetchone():
                raise ValueError("another writable operation holds the repository reservation")
            try:
                cursor = db.execute("UPDATE sessions SET dispatch_pending=1, writer=? WHERE id=? AND record=? AND dispatch_pending=0",
                                    (int(not previous.request.policy.read_only), previous.session_id, self.encode(previous)))
            except sqlite3.IntegrityError as exc:
                raise ValueError("another writable session holds the repository reservation") from exc
            if cursor.rowcount != 1:
                raise ValueError("session changed or dispatch is already reserved")
            db.execute("DELETE FROM managed_claims WHERE id=?", (previous.session_id,))

    def complete_dispatch(self, previous, updated):
        with self.transaction() as db:
            cursor = db.execute("UPDATE sessions SET record=?, dispatch_pending=0 WHERE id=? AND record=? AND dispatch_pending=1",
                                (self.encode(updated), previous.session_id, self.encode(previous)))
            if cursor.rowcount != 1:
                raise ValueError("dispatch reservation lost; reconcile manually")

    def transition(self, previous, updated):
        # Retain the writer reservation until explicit terminal lifecycle state.
        release = updated.status.value in {"closed", "cancelled"}
        with self.transaction() as db:
            cursor = db.execute("UPDATE sessions SET record=?, writer=CASE WHEN ? THEN 0 ELSE writer END WHERE id=? AND record=? AND dispatch_pending=0",
                                (self.encode(updated), release, previous.session_id, self.encode(previous)))
            if cursor.rowcount != 1:
                raise ValueError("session changed or dispatch outcome is uncertain")

    def uncertain(self):
        with self.transaction() as db:
            return tuple(self.decode(row[0]) for row in db.execute("SELECT record FROM sessions WHERE dispatch_pending=1"))

    def reconcile(self, session_id, *, external_id, reason):
        """Operator supplies an independently verified external session identity."""
        from dataclasses import replace
        from .sessions import SessionStatus
        if not external_id.strip() or not reason.strip():
            raise ValueError("verified external session identity and reconciliation reason required")
        with self.transaction() as db:
            row = db.execute("SELECT record FROM sessions WHERE id=? AND dispatch_pending=1", (session_id,)).fetchone()
            if row is None:
                raise ValueError("no uncertain dispatch")
            record = self.decode(row[0])
            updated = replace(record, status=SessionStatus.RUNNING, harness_session_id=external_id, attempt=record.attempt+1)
            db.execute("INSERT INTO reconciliation VALUES (?, ?, ?)", (session_id, external_id, reason))
            db.execute("UPDATE sessions SET record=?, dispatch_pending=0 WHERE id=?", (self.encode(updated), session_id))
            return updated

    def acquire_writer(self, kind, owner):
        """Reserve repository writes outside managed session lifecycle."""
        if kind not in {"execution", "artifact"} or not owner:
            raise ValueError("invalid writer identity")
        with self.transaction() as db:
            if db.execute("SELECT 1 FROM sessions WHERE writer=1").fetchone() or db.execute("SELECT 1 FROM external_writer").fetchone():
                raise ValueError("another writable operation holds the repository reservation")
            db.execute("INSERT INTO external_writer VALUES (1, ?, ?)", (owner, kind))

    def release_writer(self, owner):
        with self.transaction() as db:
            if db.execute("DELETE FROM external_writer WHERE owner=?", (owner,)).rowcount != 1:
                raise ValueError("writer reservation identity mismatch")

    def external_writer(self):
        with self.transaction() as db:
            row = db.execute("SELECT owner, kind FROM external_writer WHERE slot=1").fetchone()
            return {"owner": row[0], "kind": row[1]} if row else None

    def verify_managed_reservation(self, session_id, request):
        with self.transaction() as db:
            row = db.execute("SELECT record FROM sessions WHERE id=? AND dispatch_pending=1 AND writer=1", (session_id,)).fetchone()
            if row is None or self.decode(row[0]).request != request:
                raise ValueError("managed writable dispatch has no matching reservation")
            try:
                db.execute("INSERT INTO managed_claims VALUES (?)", (session_id,))
            except sqlite3.IntegrityError as exc:
                raise ValueError("managed dispatch reservation already consumed") from exc
