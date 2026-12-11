import unittest
from pathlib import Path

from specjam.execution import ExecutionOutcome, ExecutionStatus
from specjam.upstream_benchmark import CASES, WEIGHTS, digest
from specjam.upstream_experiment import collect, attach_judgments, regression_gate, render_prompt


class FakeHarness:
    name = "fixture"

    def __init__(self, directory):
        self.directory = directory

    def start(self, request):
        assert self.directory.is_dir()
        assert not list(self.directory.iterdir())
        assert request.policy.read_only
        self.prompt = render_prompt(request)
        return request.increment_id

    def status(self, execution_id):
        return "succeeded"

    def cancel(self, execution_id):
        pass

    def result(self, execution_id):
        return ExecutionOutcome(execution_id, self.name, ExecutionStatus.SUCCEEDED,
                                "2026-01-01T00:00:00Z", "2026-01-01T00:00:01Z",
                                summary="Synthetic fixture, not live evidence")


def capture(arm):
    return collect(FakeHarness, model="fixture", mode="simulated", arm=arm, run_id=arm, poll=0.01)


def judged(run, rating):
    choices = {key: allowed[0] for key, _, allowed, _ in CASES}
    judgments = {row["id"]: {"judge": "fixture", "outcome": choices[row["id"]],
                            "answer_sha256": digest(row["answer"]), "fabricated_evidence": False,
                            "ratings": {name: {"score": rating, "reason": "fixture", "excerpt": row["answer"]}
                                        for name in WEIGHTS}} for row in run["cases"]}
    return attach_judgments(run, judgments)


class UpstreamExperimentTests(unittest.TestCase):
    def test_complete_capture_and_prompt_separation(self):
        baseline, candidate = capture("baseline"), capture("candidate")
        self.assertEqual(len(candidate["cases"]), len(CASES))
        self.assertIsNone(baseline["skill_sha256"])
        self.assertTrue(candidate["skill_sha256"])
        for before, after in zip(baseline["cases"], candidate["cases"]):
            self.assertNotEqual(before["prompt_sha256"], after["prompt_sha256"])
        result = regression_gate(judged(baseline, 1), judged(candidate, 2))
        self.assertTrue(result["quality_gate_passed"])
        self.assertFalse(result["promotion_authorized"])
        self.assertEqual(result["mode"], "simulated")

    def test_no_improvement_fails_gate(self):
        self.assertFalse(regression_gate(judged(capture("baseline"), 2),
                                         judged(capture("candidate"), 2))["quality_gate_passed"])

    def test_failed_or_changed_capture_is_rejected(self):
        for field in ("status", "answer"):
            run = capture("candidate")
            if field == "status":
                run["cases"][0]["execution"]["status"] = "failed"
            else:
                run["cases"][0]["answer"] = "changed"
            with self.assertRaises(ValueError):
                judged(run, 2)

    def test_different_models_rejected(self):
        before, after = judged(capture("baseline"), 1), judged(capture("candidate"), 2)
        after["model"] = "other"
        with self.assertRaises(ValueError):
            regression_gate(before, after)
