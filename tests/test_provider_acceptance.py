import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from dataclasses import replace
from importlib.resources import files

from specjam.installer import install, scaffold_flow
from specjam.graph_engine import load_graph
from specjam.sessions import SessionManager, SessionRequest, SessionPolicy
from specjam.execution import ExecutionOutcome, ExecutionStatus, CommandProfile
from specjam.capabilities import validate_profile
from specjam.meta_runtime import MetaHarnessRuntime
from specjam.skills import SkillResolver
from specjam.artifact_writer import apply


class ProviderAcceptanceTests(unittest.TestCase):
    def test_advisory_to_reviewed_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            install(root)
            work = scaffold_flow(root, "delivery", "feature")
            harness = Mock()
            harness.start.return_value = "external"
            result = ExecutionOutcome("external", "default", ExecutionStatus.SUCCEEDED,
                                      "start", "end", summary="# Context\n\nA verified problem")
            harness.result.return_value = result
            manager = SessionManager({"default": harness}, repository_root=root)
            request = SessionRequest("run", "inc", "implementation", "Describe problem",
                                     "context-agent", SessionPolicy(read_only=True),
                                     metadata={"graph": "delivery", "stage": "context",
                                               "feature_dir": ".specjam/work/feature"})
            planned = manager.plan(request)
            manager.start(planned.session_id)
            runtime = MetaHarnessRuntime(manager, SkillResolver({}))
            with self.assertRaises(ValueError):
                runtime.prepare_artifact_proposal(planned.session_id, "01-context.md",
                                                   outcome=replace(result, summary="forged"))
            report = runtime.prepare_artifact_proposal(planned.session_id, "01-context.md", outcome=result)
            self.assertNotEqual((work / "01-context.md").read_text(), result.summary)
            apply(root, "feature", "delivery", "context", "01-context.md", result.summary,
                  expected_sha256=report["expected_sha256"], proposed_sha256=report["proposed_sha256"])
            self.assertEqual((work / "01-context.md").read_text(), result.summary)

    def test_postmortem_graph_matches_scaffold(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            install(root)
            work = scaffold_flow(root, "postmortem", "incident")
            graph = load_graph(files("specjam.payload").joinpath("workspace/graphs/postmortem-graph.json"))
            names = {name for node in graph.nodes.values() for name in node.required_artifacts}
            self.assertEqual(names, {p.name for p in work.glob("*.md")})
            self.assertEqual(len(names), 4)

    def test_non_git_codex_profile_is_read_only(self):
        argv = CommandProfile.codex(sandbox="read-only").argv
        profile = CommandProfile("codex", (*argv[:-1], "--skip-git-repo-check", "--model", "test-model", "-"))
        request = SessionRequest("run", "inc", "evaluation", "Review", "advisor", SessionPolicy(read_only=True))
        self.assertFalse(validate_profile(profile, request).repository_write)
        with self.assertRaises(ValueError):
            validate_profile(profile, replace(request, policy=SessionPolicy()))
