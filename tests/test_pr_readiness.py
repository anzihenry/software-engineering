from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from scripts.evidence_contract import build_packet, write_packet
from scripts.pr_readiness import ReadinessError, evaluate_pr, main
from scripts.source_state import source_state


class PrReadinessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Fixture")
        (self.root / "code.py").write_text("print('ok')\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.head = self.git("rev-parse", "HEAD").strip()
        self.pr = {
            "state": "open",
            "draft": False,
            "merged": False,
            "mergeable": True,
            "mergeable_state": "clean",
            "head": {"sha": self.head},
            "base": {"sha": self.head},
        }
        self.runs = [
            {
                "id": 7,
                "name": "validate",
                "status": "completed",
                "conclusion": "success",
                "head_sha": self.head,
                "html_url": "https://example.invalid/run/7",
            }
        ]

    def git(self, *arguments: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.root), *arguments], check=True, capture_output=True, text=True
        ).stdout

    def api(self, endpoint: str) -> object:
        if "/check-runs" in endpoint:
            return self.runs
        if "/pulls/" in endpoint:
            return self.pr
        raise AssertionError(endpoint)

    def evaluate(self, **overrides: object) -> dict[str, object]:
        options: dict[str, object] = {
            "root": self.root,
            "repository": "owner/repo",
            "number": 1,
            "required_checks": ["validate"],
            "api": self.api,
        }
        options.update(overrides)
        return evaluate_pr(**options, observed_at=datetime(2026, 12, 16, tzinfo=UTC))

    def test_current_head_with_successful_check_passes(self) -> None:
        packet = self.evaluate()
        self.assertEqual(packet["status"], "passed")
        self.assertEqual(packet["stage"], "05")
        self.assertEqual(packet["checks"]["github.check.validate"]["state"], "passed")
        self.assertEqual(packet["details"]["head_sha"], self.head)

    def test_missing_or_failed_required_check_blocks(self) -> None:
        self.runs = []
        packet = self.evaluate()
        self.assertEqual(packet["status"], "blocked")
        self.assertIn("REQUIRED_CHECK_MISSING", {item["code"] for item in packet["blockers"]})

        self.runs = [
            {
                "id": 8,
                "name": "validate",
                "status": "completed",
                "conclusion": "failure",
                "head_sha": self.head,
            }
        ]
        packet = self.evaluate()
        self.assertIn("REQUIRED_CHECK_NOT_SUCCESS", {item["code"] for item in packet["blockers"]})

    def test_check_from_old_head_is_stale(self) -> None:
        self.runs[0]["head_sha"] = "a" * 40
        packet = self.evaluate()
        self.assertEqual(packet["checks"]["github.check.validate"]["state"], "stale")
        self.assertIn("REQUIRED_CHECK_STALE", {item["code"] for item in packet["blockers"]})

    def test_draft_and_wrong_checkout_block(self) -> None:
        self.pr["draft"] = True
        packet = self.evaluate()
        self.assertIn("PR_IS_DRAFT", {item["code"] for item in packet["blockers"]})

        self.pr["draft"] = False
        self.pr["head"]["sha"] = "a" * 40
        packet = self.evaluate()
        self.assertIn("CHECKOUT_NOT_AT_PR_HEAD", {item["code"] for item in packet["blockers"]})

    def test_dirty_checkout_blocks(self) -> None:
        (self.root / "code.py").write_text("print('changed')\n", encoding="utf-8")
        packet = self.evaluate()
        self.assertIn("CHECKOUT_DIRTY", {item["code"] for item in packet["blockers"]})

    def test_matching_evidence_passes_and_mismatch_is_stale(self) -> None:
        digest = source_state(self.root)["digest"]
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        path = Path(outside.name) / "evidence.json"
        write_packet(
            path,
            build_packet(
                tool="quality-evidence",
                stage="04",
                scope="trial",
                source_version=digest,
                checks={"check": {"state": "passed"}},
            ),
        )
        packet = self.evaluate(evidence_paths=[path])
        self.assertEqual(packet["checks"]["evidence.1"]["state"], "passed")

        (self.root / "code.py").write_text("print('changed')\n", encoding="utf-8")
        packet = self.evaluate(evidence_paths=[path])
        self.assertEqual(packet["checks"]["evidence.1"]["state"], "stale")
        self.assertIn("EVIDENCE_SOURCE_MISMATCH", {item["code"] for item in packet["blockers"]})

    def test_one_required_check_name_is_required(self) -> None:
        with self.assertRaises(ReadinessError):
            self.evaluate(required_checks=[])

    def test_cli_reports_passed_packet(self) -> None:
        stdout = StringIO()
        with patch("scripts.pr_readiness._gh_api", side_effect=self.api), redirect_stdout(stdout):
            result = main(
                [
                    "--root",
                    str(self.root),
                    "--repository",
                    "owner/repo",
                    "--pr",
                    "1",
                    "--required-check",
                    "validate",
                ]
            )
        self.assertEqual(result, 0)
        self.assertEqual(json.loads(stdout.getvalue())["status"], "passed")


if __name__ == "__main__":
    unittest.main()
