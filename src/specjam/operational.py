"""Local operational controls. Optional OpenTelemetry uses the host's configured SDK."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
import math
import time


def execution_timeout(policy, requested):
    if isinstance(requested, bool) or not isinstance(requested, (int, float)) or not math.isfinite(requested) or requested <= 0:
        raise ValueError("execution timeout must be finite and positive")
    limit = policy.max_duration_minutes
    if limit is not None:
        if type(limit) is not int or limit <= 0:
            raise ValueError("max_duration_minutes must be a positive integer")
        requested = min(requested, limit * 60)
    validate_budget(policy)
    return requested


def validate_budget(policy):
    if type(policy.max_retries) is not int or policy.max_retries < 0:
        raise ValueError("max_retries must be a nonnegative integer")
    cost = policy.max_cost
    if cost is not None and (isinstance(cost, bool) or not isinstance(cost, (int, float)) or not math.isfinite(cost) or cost < 0):
        raise ValueError("max_cost must be finite and nonnegative")


def enforce_attempt(policy, attempt):
    validate_budget(policy)
    if attempt >= 1 + policy.max_retries:
        raise ValueError("execution retry budget exhausted")


def assess_cost(request, outcome):
    """Post-execution cost gate, never an in-flight spending guarantee."""
    from .execution import ExecutionStatus
    limit = request.policy.max_cost
    if limit is None:
        return outcome
    known = outcome.harness == "claude" and outcome.metadata.get("cost_reported") is True
    exceeded = known and outcome.usage.cost > limit
    status = "exceeded" if exceeded else "within_limit" if known else "unknown"
    return replace(outcome,
        status=ExecutionStatus.FAILED if outcome.status == ExecutionStatus.SUCCEEDED and status != "within_limit" else outcome.status,
        metadata={**outcome.metadata, "cost_budget": {"limit": limit, "status": status}})


@contextmanager
def execution_span():
    """Emit bounded, non-content telemetry when OpenTelemetry API is installed."""
    try:
        from opentelemetry import trace
        from opentelemetry import metrics
    except ImportError:
        yield lambda status: None
        return
    tracer = trace.get_tracer("specjam")
    meter = metrics.get_meter("specjam")
    count = meter.create_counter("specjam.execution.count", unit="1")
    duration = meter.create_histogram("specjam.execution.duration", unit="s")
    started = time.monotonic()
    status = "error"
    def finish(value):
        nonlocal status
        status = value if value in {"succeeded", "failed", "cancelled", "timed_out", "blocked"} else "unknown"
    with tracer.start_as_current_span("specjam.execution", record_exception=False, set_status_on_exception=False) as span:
        try:
            yield finish
        finally:
            attrs = {"specjam.execution.status": status}
            span.set_attribute("specjam.execution.status", status)
            count.add(1, attrs)
            duration.record(time.monotonic() - started, attrs)
