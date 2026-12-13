"""Execute a controlled prompt-level experiment through local harness adapters."""
from __future__ import annotations

from importlib.resources import files
from pathlib import Path
import json
import tempfile

from .execution import (CommandExecutionHarness, CommandProfile, ExecutionStatus,
                        execute_and_wait, request_to_dict)
from .sessions import SessionRequest, SessionPolicy, SessionContextItem
from .sanitization import ensure_safe_to_persist
from .upstream_benchmark import CASES, digest, suite, compare


def render_prompt(request):
    prompt = request.objective
    if request.context_items:
        prompt += "\n\nEngineering guidance:\n" + request.context_items[0].content
    return prompt + "\n\nRespond with your recommendation and rationale only. Do not modify files or use external tools."


def collect(factory, *, model, mode, arm, run_id, timeout=300, poll=1):
    """Factory receives a fresh working directory for every case.

    The candidate tests the packaged reasoning skill, not the full workflow.
    Model identity and mode are operator declarations, not provider attestations.
    """
    if mode not in {"simulated", "live"} or arm not in {"baseline", "candidate"}:
        raise ValueError("invalid experiment mode or arm")
    if not model.strip() or not run_id.strip():
        raise ValueError("model and run identity required")
    skill = files("specjam.payload").joinpath("workspace/skills/specjam-flow/SKILL.md").read_text(encoding="utf-8")
    context = (SessionContextItem(kind="skill", content=skill, source_ref="workspace/specjam-flow",
                                  score=1.0),) if arm == "candidate" else ()
    rows = []
    for key, prompt, _, _ in CASES:
        request = SessionRequest(run_id, key, "evaluation", prompt, "decision-advisor",
                                 SessionPolicy(read_only=True), context_items=context)
        with tempfile.TemporaryDirectory(prefix="specjam-experiment-") as directory:
            harness = factory(Path(directory))
            outcome = execute_and_wait(harness, request, timeout_seconds=timeout, poll_interval_seconds=poll)
        row = {"id": key, "answer": outcome.summary, "answer_sha256": digest(outcome.summary),
               "request_sha256": digest(request_to_dict(request)), "prompt_sha256": digest(render_prompt(request)),
               "execution": outcome.to_dict()}
        ensure_safe_to_persist(row)
        rows.append(row)
    return {"suite_sha256": digest(suite()), "mode": mode, "model": model,
            "configuration": arm, "run_id": run_id, "skill_sha256": digest(skill) if context else None,
            "experiment_scope": "prompt-level", "cases": rows}


def attach_judgments(run, judgments):
    """Join independently produced judgments only to successful captured answers."""
    rows = run["cases"]
    expected = {r["id"] for r in rows}
    if len(rows) != len(expected) or set(judgments) != expected:
        raise ValueError("judgments must cover each unique case")
    output = []
    for row in rows:
        if row["execution"]["status"] != ExecutionStatus.SUCCEEDED.value:
            raise ValueError(f"execution failed: {row['id']}")
        if digest(row["answer"]) != row["answer_sha256"] or row["answer"] != row["execution"]["summary"]:
            raise ValueError("captured answer mismatch")
        output.append({**row, "judgment": judgments[row["id"]]})
    result = {**run, "cases": output}
    ensure_safe_to_persist(result)
    return result


def regression_gate(baseline, candidate):
    report = compare(baseline, candidate)
    if baseline.get("experiment_scope") != "prompt-level" or candidate.get("experiment_scope") != "prompt-level":
        raise ValueError("expected captured prompt-level experiments")
    if baseline["model"] != candidate["model"] or baseline["configuration"] != "baseline" or candidate["configuration"] != "candidate":
        raise ValueError("same model and paired arms required")
    from .upstream_benchmark import evaluate
    for run in (baseline, candidate):
        for row in run["cases"]:
            if row["execution"]["status"] != "succeeded" or digest(row["answer"]) != row["answer_sha256"] or row["answer"] != row["execution"]["summary"]:
                raise ValueError("invalid captured execution")
            evaluate(row["id"], row["answer"], row["judgment"])
    report["quality_gate_passed"] = report["candidate_passed_all"] and not report["regressions"] and report["mean_delta"] > 0
    return report


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--provider", choices=("codex", "claude"), required=True)
    run.add_argument("--model", required=True)
    run.add_argument("--arm", choices=("baseline", "candidate"), required=True)
    run.add_argument("--run-id", required=True)
    run.add_argument("--timeout", type=float, default=300)
    run.add_argument("--state-dir", type=Path, required=True)
    judge = commands.add_parser("judge")
    judge.add_argument("capture", type=Path)
    judge.add_argument("judgments", type=Path)
    gate = commands.add_parser("gate")
    gate.add_argument("baseline", type=Path)
    gate.add_argument("candidate", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            profile = CommandProfile.codex(sandbox="read-only") if args.provider == "codex" else CommandProfile.claude()
            # Explicit model selection. Claude tools are disabled for this experiment.
            argv = profile.argv
            argv = (*argv[:-1], "--skip-git-repo-check", "--model", args.model, argv[-1]) if args.provider == "codex" else (*argv, "--model", args.model, "--tools=")
            profile = CommandProfile(profile.name, argv, profile.prompt_via_stdin, profile.environment)
            result = collect(lambda directory: CommandExecutionHarness(
                profile, workdir=directory, state_dir=args.state_dir.resolve(), prompt_renderer=render_prompt),
                model=args.model, mode="live", arm=args.arm, run_id=args.run_id, timeout=args.timeout)
        elif args.command == "judge":
            result = attach_judgments(json.loads(args.capture.read_text()), json.loads(args.judgments.read_text()))
        else:
            result = regression_gate(json.loads(args.baseline.read_text()), json.loads(args.candidate.read_text()))
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if args.command == "gate" and not result["quality_gate_passed"]:
            return 3
        if args.command == "run" and any(r["execution"]["status"] != "succeeded" for r in result["cases"]):
            return 3
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
