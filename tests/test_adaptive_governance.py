import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from specjam.approval import verify_approval
from specjam.baseline import baseline, baseline_origin
from specjam.delivery_assurance import assess_delivery, collect_links
from specjam.evidence_policy import documentation_only, evidence_policy

SPEC = """# FEATURE-1
## Objective
Clarify documentation
## REQ-001 — Explain behavior
Kind: functional
Source: STORY-1
Acceptance criteria:
- Explanation is available
"""


class AdaptiveGovernanceTests(unittest.TestCase):
    def test_documentation_policy_and_untraced_code(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(["git", "-C", directory, *args]).decode().strip()
            git("init")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            git("config", "commit.gpgsign", "false")
            (root / ".gitignore").write_text(".specjam/runs/\n", encoding="utf-8")
            (root / "README.md").write_text("Old documentation", encoding="utf-8")
            git("add", ".")
            git("commit", "-m", "initial")
            base = git("rev-parse", "HEAD")
            feature = root / ".specjam" / "work" / "feature"
            feature.mkdir(parents=True)
            (feature / "02-spec.md").write_text(SPEC, encoding="utf-8")
            baseline(root, feature, register=True)
            self.assertEqual(baseline_origin(root, feature), base)
            (root / "README.md").write_text("New documentation", encoding="utf-8")
            links = {"REQ-001": ["README.md"]}
            build = collect_links(SPEC, links, root)
            validation = collect_links(SPEC, links, root, validation=True)
            result = assess_delivery(SPEC, build, validation, root, require_test_outcomes=True, base_commit=base)
            self.assertEqual(result["evidence_policy"], "documentation")
            (root / "app.py").write_text("print('changed')", encoding="utf-8")
            self.assertEqual(evidence_policy(root, base, {"README.md"}), "test")
            with self.assertRaises(ValueError):
                assess_delivery(SPEC, build, validation, root, require_test_outcomes=True, base_commit=base)
            self.assertEqual(evidence_policy(root, None, {"README.md"}), "test")

    def test_documentation_paths(self):
        self.assertTrue(documentation_only({"docs/guide.md", "README.md"}))
        for paths in (set(), {"."}, {"docs/code.py"}, {"../README.md"}, {"config.yml"}):
            self.assertFalse(documentation_only(paths))

    def test_approval_checks_signature_signer_and_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            feature = root / "feature"
            feature.mkdir()
            (feature / "02-spec.md").write_text(SPEC, encoding="utf-8")
            signer, commit = "a" * 40, "b" * 40
            with patch("specjam.approval.subprocess.run") as run:
                run.side_effect = [subprocess.CompletedProcess([], 0, b""), subprocess.CompletedProcess([], 0, signer.encode()), subprocess.CompletedProcess([], 0, SPEC.encode())]
                self.assertEqual(verify_approval(root, feature, commit, signer)["commit"], commit)
                run.side_effect = [subprocess.CompletedProcess([], 0, b""), subprocess.CompletedProcess([], 0, ("c" * 40).encode())]
                with self.assertRaises(ValueError):
                    verify_approval(root, feature, commit, signer)
                run.side_effect = subprocess.CalledProcessError(1, "git")
                with self.assertRaises(ValueError):
                    verify_approval(root, feature, commit, signer)
