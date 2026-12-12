"""Session lifecycle primitives for harness-neutral incremental execution."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from enum import Enum
import json
from pathlib import Path
import time
from typing import Any, Mapping, Protocol


class SessionStrategy(str, Enum):
    REUSE = "reuse"
    NEW = "new"
    NEW_PER_INCREMENT = "new_per_increment"
    ISOLATED = "isolated"
    PARALLEL = "parallel"
    EXCLUSIVE = "exclusive"


class SessionStatus(str, Enum):
    PLANNED = "planned"
    CREATED = "created"
    RUNNING = "running"
    WAITING = "waiting"
    EVALUATING = "evaluating"
    REFLECTING = "reflecting"
    ACCEPTED = "accepted"
    LEARNED = "learned"
    RETRYING = "retrying"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"
    CLOSED = "closed"


@dataclass(frozen=True)
class SessionPolicy:
    strategy: SessionStrategy = SessionStrategy.NEW_PER_INCREMENT
    harness: str = "default"
    read_only: bool = False
    resumable: bool = True
    max_retries: int = 2
    max_duration_minutes: int | None = None
    max_cost: float | None = None

    @classmethod
    def from_dict(cls, value: Mapping[str, object] | None) -> "SessionPolicy":
        raw = value or {}
        if type(raw.get("read_only", False)) is not bool:
            raise ValueError("read_only must be boolean")
        return cls(
            strategy=SessionStrategy(str(raw.get("strategy", SessionStrategy.NEW_PER_INCREMENT.value))),
            harness=str(raw.get("harness", "default")),
            read_only=bool(raw.get("read_only", False)),
            resumable=bool(raw.get("resumable", True)),
            max_retries=int(raw.get("max_retries", 2)),
            max_duration_minutes=(int(raw["max_duration_minutes"]) if raw.get("max_duration_minutes") is not None else None),
            max_cost=(float(raw["max_cost"]) if raw.get("max_cost") is not None else None),
        )


@dataclass(frozen=True)
class SessionContextItem:
    """A bounded, cited context item delivered to one execution session."""

    kind: str
    content: str
    source_ref: str
    score: float
    metadata: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class SessionRequest:
    run_id: str
    increment_id: str
    role: str
    objective: str
    agent: str
    policy: SessionPolicy
    skills: tuple[str, ...] = ()
    input_artifacts: tuple[str, ...] = ()
    metadata: Mapping[str, object] = field(default_factory=dict)
    context_items: tuple[SessionContextItem, ...] = ()


@dataclass(frozen=True)
class SessionRecord:
    session_id: str
    request: SessionRequest
    status: SessionStatus = SessionStatus.PLANNED
    harness_session_id: str | None = None
    attempt: int = 0


@dataclass(frozen=True)
class SessionEvent:
    session_id: str
    run_id: str
    increment_id: str
    previous_status: SessionStatus | None
    status: SessionStatus
    recorded_at: str
    metadata: Mapping[str, object] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "run_id": self.run_id,
            "increment_id": self.increment_id,
            "previous_status": self.previous_status.value if self.previous_status else None,
            "status": self.status.value,
            "recorded_at": self.recorded_at,
            "metadata": dict(self.metadata),
        }


class SessionEventSink(Protocol):
    def append(self, event: SessionEvent) -> None: ...


class SessionTrailStore:
    """Append-only JSONL lifecycle events, separate from in-memory coordination."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def append(self, event: SessionEvent) -> None:
        from .audit_ledger import AuditLedger
        self.path.parent.mkdir(parents=True, exist_ok=True)
        AuditLedger(self.path.with_suffix(self.path.suffix + ".sqlite3")).append(event.to_dict())
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event.to_dict(), sort_keys=True) + "\n")

    def read(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        with self.path.open(encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]


class ExecutionHarness(Protocol):
    """Adapter contract implemented by Devin, Codex, Claude Code or a local runner."""

    def start(self, request: SessionRequest) -> str: ...
    def status(self, harness_session_id: str) -> str: ...
    def cancel(self, harness_session_id: str) -> None: ...


class SessionManager:
    """Creates a separate, auditable session for each increment or reviewer."""

    _ALLOWED_TRANSITIONS = {
        SessionStatus.PLANNED: {SessionStatus.CREATED, SessionStatus.RUNNING, SessionStatus.CANCELLED},
        SessionStatus.CREATED: {SessionStatus.RUNNING, SessionStatus.CANCELLED},
        SessionStatus.RUNNING: {SessionStatus.WAITING, SessionStatus.EVALUATING, SessionStatus.BLOCKED, SessionStatus.CANCELLED},
        SessionStatus.WAITING: {SessionStatus.RUNNING, SessionStatus.EVALUATING, SessionStatus.BLOCKED, SessionStatus.CANCELLED},
        SessionStatus.EVALUATING: {SessionStatus.REFLECTING, SessionStatus.RETRYING, SessionStatus.WAITING, SessionStatus.BLOCKED},
        SessionStatus.REFLECTING: {SessionStatus.ACCEPTED, SessionStatus.BLOCKED},
        SessionStatus.ACCEPTED: {SessionStatus.LEARNED},
        SessionStatus.LEARNED: {SessionStatus.CLOSED},
        SessionStatus.RETRYING: {SessionStatus.RUNNING, SessionStatus.BLOCKED, SessionStatus.CANCELLED},
        SessionStatus.BLOCKED: {SessionStatus.RETRYING, SessionStatus.CANCELLED},
        SessionStatus.CANCELLED: set(),
        SessionStatus.CLOSED: set(),
    }

    def __init__(
        self,
        harnesses: Mapping[str, ExecutionHarness] | None = None,
        events: SessionEventSink | None = None,
        *,
        repository_root: str | Path | None = None,
    ):
        self._harnesses = dict(harnesses or {})
        self._events = events
        self.repository_root = Path(repository_root or Path.cwd()).resolve()
        from .session_repository import SessionRepository
        self._repository = SessionRepository(self.repository_root / ".specjam/state/sessions.sqlite3")

    def register_harness(self, name: str, harness: ExecutionHarness) -> None:
        if not name.strip():
            raise ValueError("execution harness name must not be empty")
        if name in self._harnesses:
            raise ValueError(f"execution harness already registered: {name}")
        self._harnesses[name] = harness

    def harness_names(self) -> tuple[str, ...]:
        return tuple(sorted(self._harnesses))

    def plan(self, request: SessionRequest) -> SessionRecord:
        record = self._repository.create(request)
        self._record_event(record, None, SessionStatus.PLANNED)
        return record

    def start(self, session_id: str) -> SessionRecord:
        record = self._repository.get(session_id)
        self._ensure_transition(record.status, SessionStatus.RUNNING)
        from .operational import enforce_attempt, execution_timeout
        enforce_attempt(record.request.policy, record.attempt)
        execution_timeout(record.request.policy, 3600)
        try:
            harness = self._harnesses[record.request.policy.harness]
        except KeyError as exc:
            raise KeyError(f"unknown execution harness: {record.request.policy.harness}") from exc
        from .execution_authorization import authorize_session
        authorize_session(record.request, self.repository_root)
        from .execution import CommandExecutionHarness
        if isinstance(harness, CommandExecutionHarness) and harness.workdir != self.repository_root:
            raise ValueError("managed harness repository root mismatch")
        self._repository.reserve(record)
        if isinstance(harness, CommandExecutionHarness):
            external_id = harness.start_managed(record.request, session_id)
        else:
            external_id = harness.start(record.request)
        if not isinstance(external_id, str) or not external_id.strip():
            raise ValueError("uncertain dispatch: provider did not return a session identity")
        updated = replace(record, status=SessionStatus.RUNNING, harness_session_id=external_id, attempt=record.attempt + 1)
        self._repository.complete_dispatch(record, updated)
        self._record_event(updated, record.status, updated.status, {"attempt": updated.attempt})
        return updated

    def external_status(self, session_id: str) -> str:
        record = self._repository.get(session_id)
        if not record.harness_session_id:
            raise ValueError("session has not started in an execution harness")
        harness = self._harnesses[record.request.policy.harness]
        return harness.status(record.harness_session_id)

    def execution_result(self, session_id: str) -> object:
        record = self._repository.get(session_id)
        if not record.harness_session_id:
            raise ValueError("session has not started in an execution harness")
        harness = self._harnesses[record.request.policy.harness]
        reader = getattr(harness, "result", None)
        if reader is None:
            raise TypeError("configured execution harness does not expose normalized results")
        return reader(record.harness_session_id)

    def wait(self, session_id: str, *, timeout_seconds: float = 3600, poll_interval_seconds: float = 1.0) -> object:
        from .operational import execution_timeout, assess_cost
        import math
        record = self.get(session_id)
        timeout_seconds = execution_timeout(record.request.policy, timeout_seconds)
        if not math.isfinite(poll_interval_seconds) or poll_interval_seconds <= 0:
            raise ValueError("session poll interval must be finite and positive")
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            if self.external_status(session_id) in {"succeeded", "failed", "cancelled", "timed_out"}:
                result = self.execution_result(session_id)
                return assess_cost(record.request, result) if record.request.policy.max_cost is not None else result
            time.sleep(min(poll_interval_seconds, max(0.0, deadline - time.monotonic())))
        self.cancel(session_id)
        return self.execution_result(session_id)

    def cancel(self, session_id: str) -> SessionRecord:
        record = self._repository.get(session_id)
        if record.harness_session_id:
            self._harnesses[record.request.policy.harness].cancel(record.harness_session_id)
        return self.transition(session_id, SessionStatus.CANCELLED)

    def transition(
        self,
        session_id: str,
        status: SessionStatus,
        metadata: Mapping[str, object] | None = None,
    ) -> SessionRecord:
        previous = self._repository.get(session_id)
        self._ensure_transition(previous.status, status)
        record = replace(previous, status=status)
        self._repository.transition(previous, record)
        self._record_event(record, previous.status, status, metadata)
        return record

    def get(self, session_id: str) -> SessionRecord:
        return self._repository.get(session_id)

    def for_increment(self, run_id: str, increment_id: str) -> tuple[SessionRecord, ...]:
        return tuple(record for record in self._repository.all() if record.request.run_id == run_id and record.request.increment_id == increment_id)

    def uncertain_dispatches(self) -> tuple[SessionRecord, ...]:
        return self._repository.uncertain()

    def reconcile_dispatch(self, session_id: str, *, external_id: str, reason: str) -> SessionRecord:
        previous = self.get(session_id)
        record = self._repository.reconcile(session_id, external_id=external_id, reason=reason)
        self._record_event(record, previous.status, record.status, {"reconciliation_reason": reason})
        return record

    @classmethod
    def _ensure_transition(cls, previous: SessionStatus, status: SessionStatus) -> None:
        if status not in cls._ALLOWED_TRANSITIONS[previous]:
            raise ValueError(f"invalid session transition: {previous.value} -> {status.value}")

    def _record_event(
        self,
        record: SessionRecord,
        previous: SessionStatus | None,
        status: SessionStatus,
        metadata: Mapping[str, object] | None = None,
    ) -> None:
        if self._events is None:
            return
        self._events.append(SessionEvent(
            session_id=record.session_id,
            run_id=record.request.run_id,
            increment_id=record.request.increment_id,
            previous_status=previous,
            status=status,
            recorded_at=datetime.now(timezone.utc).isoformat(),
            metadata=metadata or {},
        ))
