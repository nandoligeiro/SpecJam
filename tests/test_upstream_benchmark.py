import copy
import unittest

from specjam.upstream_benchmark import CASES, WEIGHTS, compare, digest, evaluate, suite


def run(score=2, mode="simulated"):
    rows = []
    for key, prompt, allowed, guidance in CASES:
        answer = "Synthetic test fixture; not an agent response."
        rows.append({"id": key, "answer": answer, "judgment": {
            "answer_sha256": digest(answer), "judge": "fixture", "outcome": allowed[0],
            "fabricated_evidence": False,
            "ratings": {name: {"score": score, "excerpt": answer, "reason": "fixture"}
                        for name in WEIGHTS}}})
    return {"suite_sha256": digest(suite()), "mode": mode, "model": "fixture",
            "configuration": "fixture", "cases": rows}


class UpstreamBenchmarkTests(unittest.TestCase):
    def test_complete_paired_comparison(self):
        result = compare(run(1), run(2))
        self.assertEqual(result["mean_delta"], 50)
        self.assertTrue(result["candidate_passed_all"])
        self.assertFalse(result["promotion_authorized"])
        self.assertEqual(result["mode"], "simulated")

    def test_regression_and_critical_failure(self):
        candidate = run()
        candidate["cases"][0]["judgment"]["fabricated_evidence"] = True
        result = compare(run(), candidate)
        self.assertFalse(result["candidate_passed_all"])
        self.assertIn(CASES[0][0], result["regressions"])

    def test_incomplete_duplicate_and_mixed_modes_rejected(self):
        for change in ("missing", "duplicate", "mode", "suite"):
            candidate = run()
            if change == "missing":
                candidate["cases"].pop()
            elif change == "duplicate":
                candidate["cases"][0] = candidate["cases"][1]
            elif change == "mode":
                candidate["mode"] = "live"
            else:
                candidate["suite_sha256"] = "wrong"
            with self.assertRaises(ValueError):
                compare(run(), candidate)

    def test_answer_binding_and_excerpt(self):
        row = run()["cases"][0]
        with self.assertRaises(ValueError):
            evaluate(row["id"], "different answer", row["judgment"])
        row["judgment"]["ratings"]["framing"]["excerpt"] = "not present"
        with self.assertRaises(ValueError):
            evaluate(row["id"], row["answer"], row["judgment"])

    def test_wrong_decision_cannot_pass(self):
        row = run()["cases"][0]
        row["judgment"]["outcome"] = "deliver"
        self.assertFalse(evaluate(row["id"], row["answer"], row["judgment"])["passed"])
