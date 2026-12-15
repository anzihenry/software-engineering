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
from scripts.pr_readiness import ReadinessError, _gh_api, evaluate_pr, main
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

    def test_retry_history_with_failure_blocks_even_if_later_success(self) -> None:
        self.runs = [
            dict(self.runs[0], id=7, conclusion="failure"),
            dict(self.runs[0], id=8, conclusion="success"),
        ]
        packet = self.evaluate()
        check = packet["checks"]["github.check.validate"]
        self.assertEqual(check["state"], "failed")
        self.assertIn("REQUIRED_CHECK_NOT_SUCCESS", {item["code"] for item in packet["blockers"]})
        self.assertEqual([run["id"] for run in check["runs"]], [7, 8])

    def test_blocked_inner_evidence_does_not_count_as_passed(self) -> None:
        digest = source_state(self.root)["digest"]
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        path = Path(outside.name) / "blocked.json"
        write_packet(
            path,
            build_packet(
                tool="quality-evidence",
                stage="04",
                scope="trial",
                source_version=digest,
                checks={"failing": {"state": "failed", "reason": "exit code 1"}},
                blockers=[
                    {
                        "code": "COMMAND_FAILED",
                        "message": "failing check exited 1",
                        "check": "failing",
                    }
                ],
            ),
        )
        packet = self.evaluate(evidence_paths=[path])
        self.assertEqual(packet["status"], "blocked")
        self.assertEqual(packet["checks"]["evidence.1"]["state"], "blocked")
        self.assertIn("EVIDENCE_NOT_PASSED", {item["code"] for item in packet["blockers"]})

    def test_missing_draft_or_nonboolean_draft_is_an_error(self) -> None:
        for bad in (None, "false", 0):
            self.pr = dict(self.pr)
            if bad is None:
                self.pr.pop("draft", None)
            else:
                self.pr["draft"] = bad
            with self.subTest(draft=bad), self.assertRaises(ReadinessError):
                self.evaluate()

    def test_closed_pr_and_incomplete_check_are_blocked(self) -> None:
        self.pr["state"] = "closed"
        packet = self.evaluate()
        self.assertIn("PR_NOT_OPEN", {item["code"] for item in packet["blockers"]})

        self.pr["state"] = "open"
        self.runs[0].update(status="in_progress", conclusion=None)
        packet = self.evaluate()
        self.assertEqual(packet["checks"]["github.check.validate"]["state"], "not-run")
        self.assertIn("REQUIRED_CHECK_NOT_SUCCESS", {item["code"] for item in packet["blockers"]})

    def test_invalid_evidence_path_is_blocked(self) -> None:
        packet = self.evaluate(evidence_paths=[self.root / "missing.json"])
        self.assertEqual(packet["status"], "blocked")
        self.assertEqual(packet["checks"]["evidence.1"]["state"], "blocked")
        self.assertIn("EVIDENCE_INVALID", {item["code"] for item in packet["blockers"]})

    def test_gh_api_parses_paginated_check_runs_and_rejects_bad_responses(self) -> None:
        ok = subprocess.CompletedProcess([], 0, stdout='{"state": "open"}', stderr="")
        with patch("scripts.pr_readiness.subprocess.run", return_value=ok):
            self.assertEqual(_gh_api("repos/o/r/pulls/1"), {"state": "open"})
        pages = [
            {"check_runs": [{"id": 1}]},
            {"check_runs": [{"id": 2}]},
        ]
        ok = subprocess.CompletedProcess([], 0, stdout=json.dumps(pages), stderr="")
        with patch("scripts.pr_readiness.subprocess.run", return_value=ok) as run:
            self.assertEqual(
                _gh_api("repos/o/r/commits/a/check-runs?per_page=100"), [{"id": 1}, {"id": 2}]
            )
        self.assertIn("--paginate", run.call_args.args[0])
        self.assertIn("--slurp", run.call_args.args[0])

        bad = subprocess.CompletedProcess([], 0, stdout="not json", stderr="")
        with (
            patch("scripts.pr_readiness.subprocess.run", return_value=bad),
            self.assertRaises(ReadinessError),
        ):
            _gh_api("repos/o/r/pulls/1")
        failed = subprocess.CompletedProcess([], 1, stdout="", stderr="api error")
        with (
            patch("scripts.pr_readiness.subprocess.run", return_value=failed),
            self.assertRaises(ReadinessError),
        ):
            _gh_api("repos/o/r/pulls/1")

    def test_cli_turns_api_exceptions_into_error_json(self) -> None:
        for error in (ValueError("bad json"), OSError("gh missing")):
            stdout = StringIO()
            with patch("scripts.pr_readiness._gh_api", side_effect=error), redirect_stdout(stdout):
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
            self.assertEqual(result, 2)
            self.assertEqual(json.loads(stdout.getvalue())["status"], "blocked")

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
