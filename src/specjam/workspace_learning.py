"""Local, provider-neutral capture, review, recall and feedback for workspaces.

Receipts are operator-declared reviews, not authenticated human signatures.
No provider conversation history is scraped and no raw evidence is copied.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .audit_ledger import digest
from .learning import (Evaluation, EvaluationVerdict, Experience, LearningLoop,
                       MemoryLayer, ReflectionCandidate)
from .memory import MemoryKind, MemoryQuery
from .sanitization import ensure_safe_to_persist

MAX_RECEIPT_BYTES = 64_000
MAX_EVIDENCE_BYTES = 2_000_000
STAGES = {
    "discovery": {"understand", "investigate", "decide"},
    "delivery": {"context", "spec", "design", "build", "validate"},
    "postmortem": {"triage", "evidence", "root-cause", "actions", "synthesis", "follow-up"},
    "daily": {"read-only"},
}


def workspace_scope(root: Path) -> str:
    return "workspace:" + hashlib.sha256(str(root.resolve()).encode()).hexdigest()


def _text(value, field, limit=2000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"invalid {field}")
    return value


def evidence_ref(root: Path, relative: str) -> dict:
    """Fingerprint a bounded regular file within the workspace."""
    path = Path(_text(relative, "evidence path", 500))
    if path.is_absolute() or ".." in path.parts or ".git" in path.parts:
        raise ValueError("evidence must be workspace-relative")
    root = root.resolve()
    target = root / path
    if any(p.is_symlink() for p in (target, *target.parents) if p != root and p.is_relative_to(root)):
        raise ValueError("symbolic evidence is not allowed")
    if not target.is_file() or not target.resolve().is_relative_to(root):
        raise ValueError("evidence must be a workspace file")
    with target.open("rb") as handle:
        raw = handle.read(MAX_EVIDENCE_BYTES + 1)
    if len(raw) > MAX_EVIDENCE_BYTES:
        raise ValueError("evidence exceeds size limit")
    return {"path": path.as_posix(), "sha256": hashlib.sha256(raw).hexdigest()}


class WorkspaceLearning:
    def __init__(self, runtime):
        self.runtime = runtime
        self.root = runtime.root.parent.resolve()
        self.scope = workspace_scope(self.root)
        if not runtime.config or not runtime.enabled:
            raise ValueError("workspace learning is disabled or unconfigured")
        # Journal is local runtime state; a configured external DB cannot widen scope.
        directory = self.root / ".specjam" / "memory"
        if any(p.is_symlink() for p in (directory, directory.parent)):
            raise ValueError("symbolic learning journal is not allowed")
        directory.mkdir(parents=True, exist_ok=True)
        self.journal = directory / "learning.sqlite3"
        if self.journal.is_symlink():
            raise ValueError("symbolic learning journal is not allowed")

    def recall(self, objective: str, run_id: str) -> dict:
        objective = _text(objective, "objective")
        run_id = _text(run_id, "run_id", 160)
        ensure_safe_to_persist(objective, run_id)
        store = self.runtime.connect()
        config = self.runtime.memory_config
        matches = store.search(MemoryQuery(
            embedding=tuple(self.runtime.embedder().embed(objective)),
            text=objective, repository=self.scope, exclude_run_id=run_id,
            top_k=int(config.get("top_k", 3)), min_score=float(config.get("min_score", .55)),
            max_context_characters=int(config.get("max_context_characters", 12000)),
        ))
        return {"retrieval_event_id": store.last_retrieval_event_id,
                "matches": [{"id": m.record.id, "kind": m.record.kind.value,
                             "content": m.record.content, "source_ref": m.record.source_ref,
                             "score": m.score, "state": m.record.state.value} for m in matches]}

    def receipts(self) -> list[dict]:
        if not self.journal.is_file():
            return []
        with closing(sqlite3.connect(self.journal, timeout=30)) as db:
            rows = db.execute("SELECT id, payload FROM receipts WHERE scope=? ORDER BY rowid",
                              (self.scope,)).fetchall()
        result = []
        for identifier, raw in rows:
            receipt = json.loads(raw)
            if digest(receipt) != identifier:
                raise ValueError("learning journal fingerprint mismatch")
            result.append({"receipt_id": identifier, "run_id": receipt["run_id"],
                           "verdict": receipt["verdict"]})
        return result

    def retry(self, receipt_id: str) -> dict:
        if not self.journal.is_file():
            raise ValueError("learning journal not found")
        with closing(sqlite3.connect(self.journal, timeout=30)) as db:
            row = db.execute("SELECT payload FROM receipts WHERE id=? AND scope=?",
                             (receipt_id, self.scope)).fetchone()
        if not row:
            raise ValueError("unknown workspace receipt")
        receipt = json.loads(row[0])
        if digest(receipt) != receipt_id:
            raise ValueError("learning journal fingerprint mismatch")
        return self.complete(receipt)

    def complete(self, receipt: dict) -> dict:
        allowed = {"run_id", "increment_id", "graph", "stage", "objective", "verdict",
                   "evaluator", "summary", "reviewed_at", "evidence", "candidates",
                   "retrieval_event_id", "used_memory_ids"}
        if not isinstance(receipt, dict) or set(receipt) - allowed:
            raise ValueError("invalid learning receipt fields")
        if len(json.dumps(receipt, allow_nan=False).encode()) > MAX_RECEIPT_BYTES:
            raise ValueError("receipt exceeds size limit")
        ensure_safe_to_persist(receipt)
        graph = _text(receipt.get("graph"), "graph", 40)
        stage = _text(receipt.get("stage"), "stage", 40)
        if stage not in STAGES.get(graph, set()):
            raise ValueError("unknown learning graph/stage")
        run = _text(receipt.get("run_id"), "run_id", 160)
        increment = _text(receipt.get("increment_id"), "increment_id", 160)
        objective = _text(receipt.get("objective"), "objective")
        verdict = EvaluationVerdict(receipt.get("verdict"))
        reviewed_at = _text(receipt.get("reviewed_at"), "reviewed_at", 64)
        if datetime.fromisoformat(reviewed_at.replace("Z", "+00:00")).tzinfo is None:
            raise ValueError("reviewed_at requires timezone")
        evidence = receipt.get("evidence", [])
        if not isinstance(evidence, list) or not 1 <= len(evidence) <= 8:
            raise ValueError("one to eight fingerprinted evidence files required")
        refs = []
        for item in evidence:
            if not isinstance(item, dict) or set(item) != {"path", "sha256"}:
                raise ValueError("invalid evidence reference")
            observed = evidence_ref(self.root, item["path"])
            if observed != item:
                raise ValueError("evidence changed since review")
            refs.append(f"workspace://{item['path']}#sha256={item['sha256']}")
        evaluation = Evaluation(verdict, tuple(refs), _text(receipt.get("evaluator"), "evaluator", 160),
                                _text(receipt.get("summary"), "summary"))
        receipt_id = digest(receipt)
        candidates = receipt.get("candidates", [])
        if not isinstance(candidates, list) or len(candidates) > 5:
            raise ValueError("at most five reflection candidates are allowed")
        parsed = []
        for i, item in enumerate(candidates):
            if not isinstance(item, dict) or set(item) != {"kind", "content", "confidence", "layer"}:
                raise ValueError("invalid reflection candidate")
            confidence = item["confidence"]
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
                raise ValueError("confidence must be numeric")
            parsed.append(ReflectionCandidate(
                MemoryKind(item["kind"]), _text(item["content"], "reflection", 2000),
                f"learning://{receipt_id}/{i}", confidence, MemoryLayer(item["layer"])))
        if verdict is not EvaluationVerdict.ACCEPTED and parsed:
            raise ValueError("non-accepted reviews must not submit reflection candidates")
        event_id = receipt.get("retrieval_event_id")
        used = receipt.get("used_memory_ids", [])
        if not isinstance(used, list) or any(not isinstance(i, str) for i in used) or len(set(used)) != len(used):
            raise ValueError("invalid used memory IDs")
        if used and not event_id:
            raise ValueError("used memories require a retrieval event")
        if event_id and verdict is EvaluationVerdict.INCONCLUSIVE:
            raise ValueError("inconclusive review cannot score feedback")
        store = self.runtime.connect()
        score = 1.0 if verdict is EvaluationVerdict.ACCEPTED else 0.0
        if event_id:
            event_id = _text(event_id, "retrieval_event_id", 100)
            event = store.retrieval_event(event_id)
            if not event or event["query"]["repository"] != self.scope or event["query"]["exclude_run_id"] != run:
                raise ValueError("retrieval event does not belong to this workspace run")
            if not set(used) <= {item["id"] for item in event["selected"]}:
                raise ValueError("feedback contains unselected memories")
            if event["feedback_at"] and (event["used_ids"] != used or event["outcome_score"] != score):
                raise ValueError("retrieval already has different feedback")
        # Persist accepted operator declaration BEFORE projecting it; retry is safe.
        with closing(sqlite3.connect(self.journal, timeout=30)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS receipts (id TEXT PRIMARY KEY, scope TEXT, payload TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS feedback_claims (event_id TEXT PRIMARY KEY, receipt_id TEXT)")
            if event_id:
                db.execute("INSERT OR IGNORE INTO feedback_claims VALUES (?,?)", (event_id, receipt_id))
                owner = db.execute("SELECT receipt_id FROM feedback_claims WHERE event_id=?",
                                   (event_id,)).fetchone()[0]
                if owner != receipt_id:
                    raise ValueError("retrieval event already belongs to another receipt")
            db.execute("INSERT OR IGNORE INTO receipts VALUES (?,?,?)",
                       (receipt_id, self.scope, json.dumps(receipt, sort_keys=True)))
        experience = Experience(run, increment, graph, stage, objective, f"learning://{receipt_id}",
                                repository=self.scope, recorded_at=reviewed_at)
        result = LearningLoop(store, self.runtime.embedder()).learn(experience, evaluation, parsed)
        if event_id and not event["feedback_at"]:
            try:
                store.record_retrieval_feedback(event_id, used_ids=used, outcome_score=score)
            except ValueError:
                current = store.retrieval_event(event_id)
                if not current or current["used_ids"] != used or current["outcome_score"] != score:
                    raise
        return {"receipt_id": receipt_id, "verdict": verdict.value,
                "promoted": [r.id for r in result.promoted], "rejected_count": len(result.rejected),
                "feedback_recorded": bool(event_id), "review_authentication": "operator_declared"}
