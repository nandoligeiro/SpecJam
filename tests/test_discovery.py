import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from specjam.cli import main
from specjam.discovery import SECTIONS, handoff, verify_handoff
from specjam.installer import install, scaffold_flow
from specjam.graph_engine import load_graph, route
from specjam.model import RouteState


def artifacts(decision):
    return {name: "# Discovery\n" + "\n".join(
        f"## {section}\n{decision if section == 'Decision' else 'Substantive discovery content'}"
        for section in sections) for name, sections in SECTIONS.items()}


class DiscoveryTests(unittest.TestCase):
    def test_decisions_are_derived_from_content(self):
        graph = load_graph(Path(__file__).parents[1] / "src/specjam/payload/workspace/graphs/discovery-graph.json")
        for choice, target in (("stop", "stopped"), ("investigate", "investigate"), ("deliver", "done")):
            docs = artifacts(choice)
            result = route(graph, RouteState("decide", frozenset(docs), {"deliver": True}, discovery_artifacts=docs))
            self.assertEqual(result.next_stage, target)
            self.assertEqual(result.discovery_decision, choice)
            self.assertEqual(len(result.discovery_sha256), 64)
        docs = artifacts("unknown")
        self.assertTrue(route(graph, RouteState("decide", frozenset(docs), discovery_artifacts=docs)).blocked)

    def test_recorded_handoff_and_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            install(root)
            source = scaffold_flow(root, "discovery", "initiative")
            def write(choice):
                for name, content in artifacts(choice).items():
                    (source / name).write_text(content, encoding="utf-8")
            write("deliver")
            with self.assertRaises(ValueError):
                handoff(root, source, "feature")
            def decide():
                with contextlib.redirect_stdout(io.StringIO()):
                    return main(["route", "--graph", str(root / ".specjam/graphs/discovery-graph.json"),
                                 "--stage", "decide", "--feature-dir", str(source), "--repository-root", str(root)])
            self.assertEqual(decide(), 0)
            feature = handoff(root, source, "feature")
            verify_handoff(root, feature)
            self.assertEqual(handoff(root, source, "feature"), feature)
            write("stop")
            self.assertEqual(decide(), 0)
            with self.assertRaises(ValueError):
                handoff(root, source, "other")
            with self.assertRaises(ValueError):
                verify_handoff(root, feature)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["route", "--graph", str(root / ".specjam/graphs/delivery-graph.json"),
                                       "--stage", "context", "--feature-dir", str(feature),
                                       "--repository-root", str(root)]), 2)
