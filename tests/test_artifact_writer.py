import tempfile
import unittest
from pathlib import Path

from specjam.artifact_writer import prepare, apply
from specjam.installer import install, scaffold_flow
from specjam.baseline import baseline

PROBLEM = "# Problem\n## Purpose\nPrevent duplicate work\n## Problem\nDuplicates\n## Affected parties\nConsumers\n## Expected outcome\nUnique IDs\n"
SPEC = "# FEATURE-1\n## Objective\nPrevent duplicates\n## REQ-001 — Preserve unique IDs\nKind: functional\nSource: Context\nAcceptance criteria:\n- IDs are unique\n"


class ArtifactWriterTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        install(self.root)

    def accept(self, slug, graph, stage, name, content):
        args = (self.root, slug, graph, stage, name, content)
        report = prepare(*args)
        return apply(*args, expected_sha256=report["expected_sha256"],
                     proposed_sha256=report["proposed_sha256"])

    def test_discovery_proposal_and_stale_content(self):
        work = scaffold_flow(self.root, "discovery", "initiative")
        args = (self.root, "initiative", "discovery", "understand", "01-problem.md", PROBLEM)
        report = prepare(*args)
        self.assertNotEqual((work / "01-problem.md").read_text(), PROBLEM)
        with self.assertRaisesRegex(ValueError, "proposal changed"):
            apply(*args, expected_sha256=report["expected_sha256"], proposed_sha256="bad")
        apply(*args, expected_sha256=report["expected_sha256"], proposed_sha256=report["proposed_sha256"])
        self.assertEqual((work / "01-problem.md").read_text(), PROBLEM)
        with self.assertRaisesRegex(ValueError, "proposal changed"):
            apply(*args, expected_sha256=report["expected_sha256"], proposed_sha256=report["proposed_sha256"])

    def test_stage_scope_and_structural_validation(self):
        scaffold_flow(self.root, "discovery", "initiative")
        for name in ("../escape.md", "03-decision.md", "AGENTS.md"):
            with self.assertRaises(ValueError):
                prepare(self.root, "initiative", "discovery", "understand", name, PROBLEM)
        with self.assertRaises(ValueError):
            prepare(self.root, "initiative", "discovery", "understand", "01-problem.md", "# Problem")
        with self.assertRaises(ValueError):
            prepare(self.root, "../escape", "discovery", "understand", "01-problem.md", PROBLEM)

    def test_link_protection(self):
        work = scaffold_flow(self.root, "discovery", "initiative")
        target = self.root / "outside.md"
        target.write_text("untouched")
        path = work / "01-problem.md"
        path.unlink()
        path.symlink_to(target)
        with self.assertRaises(ValueError):
            prepare(self.root, "initiative", "discovery", "understand", path.name, PROBLEM)
        self.assertEqual(target.read_text(), "untouched")

    def test_initial_spec_and_registered_revision(self):
        work = scaffold_flow(self.root, "delivery", "feature")
        self.accept("feature", "delivery", "spec", "02-spec.md", SPEC)
        baseline(self.root, work, register=True)
        modified = SPEC.replace("IDs are unique", "IDs remain ordered")
        with self.assertRaisesRegex(ValueError, "controlled revision"):
            self.accept("feature", "delivery", "spec", "02-spec.md", modified)
        self.assertEqual((work / "02-spec.md").read_text(), SPEC)
