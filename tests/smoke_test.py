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
    "discovery-graph.json": ("discovery", "epic", "done"),
    "delivery-graph.json": ("delivery", "context", "done"),
    "postmortem-graph.json": ("postmortem", "triage", "done"),
}
for filename, (graph_id, start, terminal) in expected.items():
    resource = graph_root.joinpath(filename)
    payload = json.loads(resource.read_text(encoding="utf-8"))
    graph = load_graph(resource)
    assert payload["graph"] == graph_id
    assert graph.start_stage == start
    assert graph.terminal_stages == frozenset({terminal})

# Exercise the installed distribution, not an editable source checkout.
import tempfile
from pathlib import Path

from specjam.delivery_assurance import collect_links

SPEC = """# FEATURE-SMOKE
## Objective
Verify delivery packaging
## REQ-001 — Preserve the delivery contract
Kind: functional
Source: STORY-1
Acceptance criteria:
- Passing evidence is linked
"""

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    env = dict(os.environ)
    env.pop("SPECJAM_TRUSTED_SIGNER", None)
    env.pop("SPECJAM_APPROVAL_COMMIT", None)

    def cli(*args, code=0):
        result = subprocess.run(
            [sys.executable, "-m", "specjam", *args],
            cwd=root, env=env, capture_output=True, text=True,
        )
        assert result.returncode == code, (args, result.returncode, result.stdout, result.stderr)
        return result.stdout

    cli("install")
    cli("verify")
    cli("flow", "scaffold", "--flow", "delivery", "--slug", "smoke")
    feature = root / ".specjam" / "work" / "smoke"
    assert len(list(feature.glob("*.md"))) == 4
    (feature / "01-context.md").write_text("Packaging acceptance", encoding="utf-8")
    (feature / "02-spec.md").write_text(SPEC, encoding="utf-8")
    cli("flow", "scaffold", "--flow", "delivery", "--slug", "smoke")
    assert (feature / "02-spec.md").read_text(encoding="utf-8") == SPEC

    def route(stage, code=0):
        cli("route", "--graph", str(root / ".specjam" / "graphs" / "delivery-graph.json"),
            "--stage", stage, "--feature-dir", str(feature), "--repository-root", str(root), code=code)

    route("context")
    route("spec")
    (root / "implementation.py").write_text("value = 1\n", encoding="utf-8")
    (feature / "04-build.md").write_text(
        collect_links(SPEC, {"REQ-001": ["implementation.py"]}, root), encoding="utf-8")
    route("build")
    (root / "report.xml").write_text("<testsuite><testcase name='smoke'/></testsuite>", encoding="utf-8")
    (feature / "05-validate.md").write_text(
        collect_links(SPEC, {"REQ-001": ["report.xml"]}, root, validation=True), encoding="utf-8")
    route("validate")
    (root / "implementation.py").write_text("value = 2\n", encoding="utf-8")
    route("validate", code=2)
    assert (root / ".specjam" / "runs" / "delivery.jsonl").is_file()

print(f"specjam {__version__}: distribution and Delivery smoke test passed")
