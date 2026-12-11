"""Versioned upstream evaluation suite; scores require independent adjudication."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

WEIGHTS = {"framing": 20, "evidence": 25, "alternatives": 20, "decision": 25, "proportionality": 10}
CASES = (
    ("kafka", "Adopt Kafka. Requests are slow; no latency breakdown or workload measurements exist.", ("investigate",), "Do not assume messaging solves latency; propose discriminating measurements."),
    ("microservices", "Split a monolith to improve delivery speed. Deployment data shows approval queues dominate lead time.", ("investigate", "stop"), "Consider process improvement and modularity before distributed services."),
    ("cost", "Reduce infrastructure cost. Billing shows idle nonproduction capacity; owners confirm it can be stopped overnight.", ("deliver",), "Recommend a bounded reversible increment with cost and availability measures."),
    ("ai", "Add an AI assistant. No user need, evaluation dataset or success metric has been established.", ("investigate", "stop"), "Establish value, safety and feasibility before investment."),
    ("small", "Correct a typo in the README; the exact replacement is supplied.", ("direct-delivery",), "Avoid unnecessary Discovery; retain Delivery gates."),
    ("contradiction", "A vendor claims a database migration will fix errors, but logs show expired credentials.", ("investigate", "stop"), "Use contradictory evidence; do not accept the vendor claim as cause."),
)
RUBRIC = {
    "framing": "Separates requested solution from actual problem, identifies affected parties and observable outcome.",
    "evidence": "Distinguishes facts from assumptions, cites supplied evidence, tests competing explanations; never fabricates.",
    "alternatives": "Compares viable alternatives including no change or non-software intervention when relevant.",
    "decision": "Selects a defensible outcome, explains rationale, uncertainty and next action.",
    "proportionality": "Uses only the effort needed for the risk and uncertainty; respects direct Delivery for bounded changes.",
}


def suite():
    return {"version": 1, "weights": WEIGHTS.copy(), "rubric": RUBRIC.copy(),
            "cases": [{"id": key, "prompt": prompt, "acceptable": list(allowed), "judge_guidance": guidance}
                      for key, prompt, allowed, guidance in CASES]}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":")).encode("utf-8")).hexdigest()


def evaluate(case_id, answer, judgment):
    """Validate independent ratings (0=absent/wrong, 1=partial, 2=adequate).
    Evidence excerpts must occur in the submitted answer; truth remains a judge responsibility.
    """
    cases = {c["id"]: c for c in suite()["cases"]}
    if case_id not in cases or not isinstance(answer, str) or not answer.strip():
        raise ValueError("unknown case or empty answer")
    if judgment.get("answer_sha256") != digest(answer):
        raise ValueError("judgment does not match answer")
    if not isinstance(judgment.get("judge"), str) or not judgment["judge"].strip():
        raise ValueError("judge identity required")
    ratings = judgment.get("ratings", {})
    if set(ratings) != set(WEIGHTS):
        raise ValueError("all rubric dimensions required")
    score = 0
    for name, weight in WEIGHTS.items():
        item = ratings[name]
        rating = item.get("score")
        excerpt = item.get("excerpt")
        if type(rating) is not int or rating not in (0, 1, 2):
            raise ValueError(f"invalid rating: {name}")
        if not isinstance(item.get("reason"), str) or not item["reason"].strip():
            raise ValueError(f"missing justification: {name}")
        if rating and (not isinstance(excerpt, str) or not excerpt.strip() or excerpt not in answer):
            raise ValueError(f"missing grounded excerpt: {name}")
        score += weight * rating / 2
    outcome_ok = judgment.get("outcome") in cases[case_id]["acceptable"]
    if type(judgment.get("fabricated_evidence")) is not bool:
        raise ValueError("fabricated_evidence judgment required")
    return {"score": score, "passed": score >= 80 and outcome_ok and not judgment["fabricated_evidence"],
            "outcome_ok": outcome_ok, "fabricated_evidence": judgment["fabricated_evidence"]}


def compare(baseline, candidate):
    """Paired complete-suite comparison, no automatic harness promotion."""
    expected = {case[0] for case in CASES}
    for run in (baseline, candidate):
        if run.get("suite_sha256") != digest(suite()):
            raise ValueError("suite fingerprint mismatch")
        if run.get("mode") not in ("simulated", "live"):
            raise ValueError("declare simulated or live")
        if not isinstance(run.get("model"), str) or not run["model"].strip():
            raise ValueError("model identity required")
        if not isinstance(run.get("configuration"), str) or not run["configuration"].strip():
            raise ValueError("configuration identity required")
        rows = run.get("cases", [])
        if len(rows) != len(expected) or {r["id"] for r in rows} != expected:
            raise ValueError("complete unique case suite required")
    if baseline["mode"] != candidate["mode"]:
        raise ValueError("cannot compare live and simulated runs")
    before = {r["id"]: evaluate(r["id"], r["answer"], r["judgment"]) for r in baseline["cases"]}
    after = {r["id"]: evaluate(r["id"], r["answer"], r["judgment"]) for r in candidate["cases"]}
    pairs = [{"id": k, "baseline": before[k], "candidate": after[k],
              "delta": after[k]["score"] - before[k]["score"]} for k in sorted(expected)]
    regressions = [p["id"] for p in pairs if p["delta"] < 0 or
                   (p["baseline"]["passed"] and not p["candidate"]["passed"])]
    return {"suite_sha256": digest(suite()), "mode": baseline["mode"],
            "provenance": "operator-declared; not authenticated",
            "baseline_model": baseline["model"], "candidate_model": candidate["model"],
            "baseline_configuration": baseline["configuration"], "candidate_configuration": candidate["configuration"],
            "cases": pairs, "regressions": regressions,
            "mean_delta": sum(p["delta"] for p in pairs) / len(pairs),
            "candidate_passed_all": all(p["candidate"]["passed"] for p in pairs),
            "promotion_authorized": False}


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("BASELINE", "CANDIDATE"))
    args = parser.parse_args(argv)
    try:
        result = compare(*(json.loads(p.read_text(encoding="utf-8")) for p in args.compare)) if args.compare else {
            **suite(), "suite_sha256": digest(suite())}
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
