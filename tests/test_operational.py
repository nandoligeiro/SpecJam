import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from specjam.operational import execution_timeout, enforce_attempt, assess_cost
from specjam.execution import ExecutionOutcome, ExecutionStatus, ExecutionUsage
from specjam.sessions import SessionPolicy, SessionRequest
from specjam.runtime_diagnostics import inspect_runtime
from specjam.audit_ledger import AuditLedger
from specjam.session_repository import SessionRepository


class OperationalTests(unittest.TestCase):
    def test_budget_limits(self):
        policy = SessionPolicy(max_duration_minutes=2, max_retries=1)
        self.assertEqual(execution_timeout(policy, 3600), 120)
        enforce_attempt(policy, 1)
        with self.assertRaises(ValueError):
            enforce_attempt(policy, 2)
        for value in (float("nan"), float("inf"), 0, -1):
            with self.assertRaises(ValueError):
                execution_timeout(policy, value)

    def test_cost_gate(self):
        request = SessionRequest("run", "inc", "evaluation", "Review", "advisor",
                                 SessionPolicy(read_only=True, max_cost=1))
        from dataclasses import replace
        outcome = ExecutionOutcome("id", "claude", ExecutionStatus.SUCCEEDED, "start", "end",
                                   usage=ExecutionUsage(cost=2), metadata={"cost_reported": True})
        self.assertEqual(assess_cost(request, outcome).status, ExecutionStatus.FAILED)
        self.assertEqual(assess_cost(request, replace(outcome, metadata={})).metadata["cost_budget"]["status"], "unknown")
        self.assertEqual(assess_cost(request, replace(outcome, usage=ExecutionUsage(cost=0.5))).status, ExecutionStatus.SUCCEEDED)

    def test_doctor_detects_uncertain_dispatch_and_corrupt_audit(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict("os.environ", {"SPECJAM_TRUSTED_SIGNER": "", "SPECJAM_APPROVAL_COMMIT": ""}):
            root = Path(directory)
            self.assertTrue(inspect_runtime(root)["healthy"])
            self.assertFalse((root / ".specjam").exists())
            repository = SessionRepository(root / ".specjam/state/sessions.sqlite3")
            request = SessionRequest("run", "inc", "evaluation", "Review", "advisor", SessionPolicy(read_only=True))
            repository.reserve(repository.create(request))
            path = root / ".specjam/runs/delivery.jsonl.sqlite3"
            AuditLedger(path).append({"event": "route"})
            import sqlite3
            from contextlib import closing
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE events SET hash='invalid'")
            report = inspect_runtime(root)
            self.assertFalse(report["healthy"])
            self.assertIn("uncertain_dispatch", report["issues"])
            self.assertIn("audit_chain_invalid", report["issues"])
