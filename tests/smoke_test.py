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
