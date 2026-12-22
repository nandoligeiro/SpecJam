import json
import io
from contextlib import redirect_stdout
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path

from specjam.semantic import SemanticRuntime
from specjam.sessions import SessionPolicy, SessionRequest
from specjam.workspace_learning import WorkspaceLearning, evidence_ref


class Embedder:
    model = "fake"
    dimensions = 3

    def embed(self, text):
        return (1.0, 0.0, 0.0)


class WorkspaceLearningTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        config = self.root / ".specjam/config.json"
        config.parent.mkdir()
        config.write_text(json.dumps({"memory": {"backend": "exact", "min_score": 0,
                            "embedding": {"model": "fake", "provider": "fake"}}}))
        self.runtime = SemanticRuntime(config, embedder=Embedder())
        self.learning = WorkspaceLearning(self.runtime)
        (self.root / "evidence.md").write_text("Reviewed test outcome")
        self.receipt = {
            "run_id": "old", "increment_id": "finish", "graph": "postmortem", "stage": "follow-up",
            "objective": "Kafka retry", "verdict": "accepted", "evaluator": "operator",
            "summary": "Reviewed evidence", "reviewed_at": "2026-12-21T00:00:00Z",
            "evidence": [evidence_ref(self.root, "evidence.md")],
            "candidates": [{"kind": "procedure", "content": "Verify Kafka retry limits",
                            "confidence": 0.95, "layer": "semantic"}],
        }

    def test_postmortem_recall_in_delivery_and_retry(self):
        first = self.learning.complete(self.receipt)
        self.assertEqual(len(first["promoted"]), 1)
        self.assertEqual(first, self.learning.complete(self.receipt))
        self.assertEqual(first, self.learning.retry(first["receipt_id"]))
        self.assertEqual(len(self.learning.receipts()), 1)
        self.assertEqual(self.runtime.connect().count(), 1)
        recall = self.learning.recall("Kafka retry", "new")
        self.assertEqual(recall["matches"][0]["id"], first["promoted"][0])
        request = SessionRequest("new", "build", "implementation", "Kafka retry", "agent",
                                 SessionPolicy(), metadata={"graph": "delivery", "stage": "build"})
        self.assertEqual(self.runtime.enrich(request).context_items[0].metadata["memory_id"],
                         first["promoted"][0])
        self.assertEqual(self.learning.recall("Kafka retry", "old")["matches"], [])

    def test_feedback_only_consumed_and_idempotent(self):
        record_id = self.learning.complete(self.receipt)["promoted"][0]
        recall = self.learning.recall("Kafka", "new")
        receipt = {**self.receipt, "run_id": "new", "verdict": "rejected", "candidates": [],
                   "retrieval_event_id": recall["retrieval_event_id"], "used_memory_ids": [record_id]}
        self.learning.complete(receipt)
        self.learning.complete(receipt)
        self.assertEqual(self.runtime.connect().get(record_id).usage_count, 1)
        self.assertEqual(self.runtime.connect().get(record_id).success_score, 0.0)
        with self.assertRaises(ValueError):
            self.learning.complete({**receipt, "run_id": "wrong"})
        with self.assertRaises(ValueError):
            self.learning.complete({**receipt, "summary": "Another review of same event"})

    def test_drift_secret_and_rejected_candidates_fail(self):
        with self.assertRaises(ValueError):
            self.learning.complete({**self.receipt, "verdict": "rejected"})
        with self.assertRaises(ValueError):
            self.learning.complete({**self.receipt, "summary": "password=supersecretpassword"})
        (self.root / "evidence.md").write_text("changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.learning.complete(self.receipt)
        self.assertEqual(self.runtime.connect().count(), 0)

    def test_cross_workspace_shared_db_isolated(self):
        self.learning.complete(self.receipt)
        other = self.root / "other/.specjam/config.json"
        other.parent.mkdir(parents=True)
        other.write_text(json.dumps({"memory": {"backend": "exact", "min_score": 0,
                        "path": str(self.runtime.database_path.resolve()),
                        "embedding": {"model": "fake", "provider": "fake"}}}))
        runtime = SemanticRuntime(other, embedder=Embedder())
        self.assertEqual(WorkspaceLearning(runtime).recall("Kafka", "new")["matches"], [])

    def test_cli_bridge_round_trip(self):
        from specjam.cli import main
        stdout = io.StringIO()
        with patch("specjam.cli.SemanticRuntime", return_value=self.runtime), \
                patch("sys.stdin", io.TextIOWrapper(io.BytesIO(json.dumps(self.receipt).encode()))), \
                redirect_stdout(stdout):
            self.assertEqual(main(["learning", "complete", "--target", str(self.root)]), 0)
        stored = json.loads(stdout.getvalue())
        self.assertEqual(len(stored["promoted"]), 1)
        stdout = io.StringIO()
        with patch("specjam.cli.SemanticRuntime", return_value=self.runtime), redirect_stdout(stdout):
            self.assertEqual(main(["learning", "recall", "--target", str(self.root),
                                   "--objective", "Kafka", "--run-id", "next"]), 0)
        self.assertEqual(json.loads(stdout.getvalue())["matches"][0]["id"], stored["promoted"][0])

    def test_evidence_paths_bounded(self):
        with self.assertRaises(ValueError):
            evidence_ref(self.root, "../outside")
        (self.root / "link").symlink_to(self.root / "evidence.md")
        with self.assertRaises(ValueError):
            evidence_ref(self.root, "link")

if __name__ == "__main__":
    unittest.main()
