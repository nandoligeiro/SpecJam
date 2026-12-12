import contextlib
import io
import json
import tempfile
import unittest
from unittest.mock import patch

from specjam.enterprise_assurance import assess_enterprise, PRODUCTION_BLOCKERS
from specjam.cli import main


class EnterpriseAssuranceTests(unittest.TestCase):
    def test_healthy_local_environment_cannot_override_product_blockers(self):
        runtime = {
            "healthy": True,
            "sessions": {"uncertain": 0, "writers": 0},
            "approval_configured": True,
            "providers": {"codex": {"installed": True}, "claude": {"installed": True}},
        }
        with patch("specjam.enterprise_assurance.inspect_runtime", return_value=runtime):
            report = assess_enterprise(".")
        self.assertTrue(all(report["local_checks"].values()))
        self.assertEqual(report["production_decision"], "NO_GO")
        self.assertFalse(report["production_authorized"])
        self.assertEqual({row["id"] for row in report["blockers"]}, set(PRODUCTION_BLOCKERS))

    def test_unhealthy_state_adds_blockers(self):
        runtime = {
            "healthy": False,
            "sessions": {"uncertain": 2, "writers": 1},
            "approval_configured": False,
            "providers": {"codex": {"installed": False}, "claude": {"installed": False}},
        }
        with patch("specjam.enterprise_assurance.inspect_runtime", return_value=runtime):
            report = assess_enterprise(".")
        self.assertFalse(any(report["local_checks"].values()))
        self.assertIn("no_uncertain_dispatch", {row["id"] for row in report["blockers"]})

    def test_cli_fails_closed_without_creating_workspace(self):
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(["assurance", "--target", directory])
            self.assertEqual(code, 3)
            self.assertFalse(json.loads(output.getvalue())["production_authorized"])
            self.assertFalse((Path(directory) / ".specjam").exists())

    def test_even_without_registered_blockers_no_automatic_authorization(self):
        runtime = {
            "healthy": True,
            "sessions": {"uncertain": 0, "writers": 0},
            "approval_configured": True,
            "providers": {"codex": {"installed": True}, "claude": {"installed": True}},
        }
        with patch("specjam.enterprise_assurance.inspect_runtime", return_value=runtime), patch.dict(
            PRODUCTION_BLOCKERS, {}, clear=True
        ):
            report = assess_enterprise(".")
        self.assertEqual(report["production_decision"], "REVIEW_REQUIRED")
        self.assertFalse(report["production_authorized"])
