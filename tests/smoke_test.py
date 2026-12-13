"""Smoke test executed against built wheel and source distributions."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from importlib.metadata import version
from importlib.resources import files

from specjam import __version__
from specjam.graph_engine import load_graph


expected_version = os.environ.get("SPECJAM_EXPECTED_VERSION", version("specjam")).removeprefix("v")
assert __version__ == expected_version, (__version__, expected_version)

subprocess.run([sys.executable, "-m", "specjam", "--help"], check=True, stdout=subprocess.DEVNULL)

graph_root = files("specjam.payload").joinpath("workspace", "graphs")
expected = {
    "discovery-graph.json": ("discovery", "understand", "done"),
    "delivery-graph.json": ("delivery", "context", "done"),
    "postmortem-graph.json": ("postmortem", "triage", "done"),
}
for filename, (graph_id, start, terminal) in expected.items():
    resource = graph_root.joinpath(filename)
    payload = json.loads(resource.read_text(encoding="utf-8"))
    graph = load_graph(resource)
    assert payload["graph"] == graph_id
    assert graph.start_stage == start
    assert graph.terminal_stages == (frozenset({"done", "stopped"}) if graph_id == "discovery" else frozenset({terminal}))

print(f"specjam {__version__}: distribution smoke test passed")


# Exercise only the installed CLI from a clean consumer workspace.
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="specjam-consumer-") as directory:
    root = Path(directory)
    env = dict(os.environ)
    for key in ("PYTHONPATH", "SPECJAM_TRUSTED_SIGNER", "SPECJAM_APPROVAL_COMMIT"):
        env.pop(key, None)

    def cli(*args, expected=0):
        result = subprocess.run([sys.executable, "-m", "specjam", *map(str, args)],
                                cwd=root, env=env, capture_output=True, text=True)
        assert result.returncode == expected, (args, result.returncode, result.stdout, result.stderr)
        return result.stdout

    def write(path, text):
        path.write_text(text, encoding="utf-8")

    def route(flow, stage, work, expected=0):
        return json.loads(cli("route", "--graph", root / ".specjam/graphs" / f"{flow}-graph.json",
                              "--stage", stage, "--feature-dir", work, "--repository-root", root,
                              "--run-id", "smoke", expected=expected))

    cli("install")
    cli("verify")
    assurance = json.loads(cli("assurance", expected=3))
    assert assurance["production_decision"] == "NO_GO"
    assert assurance["production_authorized"] is False
    cli("flow", "scaffold", "--flow", "postmortem", "--slug", "incident")
    incident = root / ".specjam/work/incident"
    assert {p.name for p in incident.glob("*.md")} == {"01-triage.md", "02-root-cause.md", "03-actions.md", "04-follow-up.md"}
    cli("flow", "scaffold", "--flow", "discovery", "--slug", "initiative")
    upstream = root / ".specjam/work/initiative"
    assert len(list(upstream.glob("*.md"))) == 3
    assert route("discovery", "understand", upstream, expected=2)["blocked"]
    write(upstream / "01-problem.md", "# Problem\n## Purpose\nPrevent duplicate work\n## Problem\nRepeated identifiers\n## Affected parties\nConsumers\n## Expected outcome\nUnique identifiers\n")
    assert route("discovery", "understand", upstream)["next_stage"] == "investigate"
    write(upstream / "02-investigation.md", "# Investigation\n## Evidence\nFixture contains duplicate identifiers\n## Hypotheses\nMissing deduplication\n## Constraints\nPreserve order\n## Uncertainties\nProduction distribution unknown\n")
    assert route("discovery", "investigate", upstream)["next_stage"] == "decide"
    decision = "# Decision\n## Alternatives\nDeduplicate or leave unchanged\n## Trade-offs\nMemory for unique IDs\n## Decision\n{}\n## Rationale\nFixture reproduces duplicates\n## Next steps\nTest order preservation\n"
    write(upstream / "03-decision.md", decision.format("stop"))
    assert route("discovery", "decide", upstream)["next_stage"] == "stopped"
    cli("handoff", "--discovery-dir", upstream, "--slug", "feature", expected=2)
    write(upstream / "03-decision.md", decision.format("deliver"))
    assert route("discovery", "decide", upstream)["next_stage"] == "done"
    cli("handoff", "--discovery-dir", upstream, "--slug", "feature")
    feature = root / ".specjam/work/feature"
    assert len(list(feature.glob("*.md"))) == 4
    context = (feature / "01-context.md").read_text(encoding="utf-8")
    assert "Discovery SHA256:" in context
    cli("flow", "scaffold", "--flow", "delivery", "--slug", "feature")
    assert (feature / "01-context.md").read_text(encoding="utf-8") == context
    assert route("delivery", "context", feature)["next_stage"] == "spec"
    assert route("delivery", "spec", feature, expected=2)["blocked"]
    spec = feature / "02-spec.md"
    write(spec, "# FEATURE-1\n## Objective\nPrevent duplicates\n## REQ-001 — Preserve unique IDs in order\nKind: functional\nSource: Discovery decision\nAcceptance criteria:\n- Duplicate IDs appear once in original order\n")
    assert route("delivery", "spec", feature)["next_stage"] == "build"
    write(root / "implementation.py", "def unique(ids):\n    return list(dict.fromkeys(ids))\n")
    write(feature / "04-build.md", cli("collect-evidence", "--spec", spec, "--repository-root", root,
                                       "--link", "REQ-001=implementation.py"))
    assert route("delivery", "build", feature)["next_stage"] == "validate"
    # Generate the XML fixture from an actual assertion against the implementation.
    test = "from implementation import unique\nassert unique([2, 1, 2]) == [2, 1]\n"
    write(root / "check.py", test)
    subprocess.run([sys.executable, "check.py"], cwd=root, env=env, check=True)
    write(root / "report.xml", "<testsuite><testcase name='unique_order'/></testsuite>")
    write(feature / "05-validate.md", cli("collect-evidence", "--spec", spec, "--repository-root", root,
                                         "--link", "REQ-001=report.xml", "--validation"))
    assert route("delivery", "validate", feature)["next_stage"] == "done"
    write(upstream / "03-decision.md", decision.format("investigate"))
    assert route("delivery", "validate", feature, expected=2)["blocked"]
    assert (root / ".specjam/runs/discovery.jsonl").is_file()
    assert (root / ".specjam/runs/delivery.jsonl").is_file()

print("Installed consumer Discovery-to-Delivery acceptance passed")
