from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path

from scripts.evidence_contract import read_packet
from scripts.quality_evidence import (
    PlanError,
    check_current,
    load_plan,
    main,
    run_plan,
)


class QualityEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Fixture")
        (self.root / ".gitignore").write_text(".local-evidence/\n", encoding="utf-8")
        (self.root / "code.py").write_text("print('ok')\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.work = self.root / ".local-evidence"
        self.work.mkdir()

    def git(self, *arguments: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.root), *arguments],
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def write_plan(self, checks: list[dict[str, object]], name: str = "plan.json") -> Path:
        path = self.work / name
        path.write_text(
            json.dumps({"schema_version": 1, "scope": "fixture scope", "checks": checks}),
            encoding="utf-8",
        )
        return path

    def run_checks(self, checks: list[dict[str, object]]) -> dict[str, object]:
        return run_plan(
            self.root,
            self.write_plan(checks),
            self.work / "evidence.json",
            observed_at=datetime(2026, 12, 16, tzinfo=UTC),
        )

    def test_passing_plan_records_hash_bound_evidence(self) -> None:
        packet = self.run_checks(
            [{"id": "unit-tests", "argv": [sys.executable, "-c", "print('hello')"]}]
        )

        self.assertEqual(packet["status"], "passed")
        self.assertEqual(packet["checks"]["unit-tests"]["state"], "passed")
        self.assertEqual(packet["checks"]["unit-tests"]["exit_code"], 0)
        self.assertEqual(len(packet["evidence"]), 2)
        self.assertIn("hello", (self.work / "evidence.json.unit-tests.stdout.log").read_text())
        stored = read_packet(self.work / "evidence.json")
        self.assertEqual(stored, packet)
        self.assertEqual(
            packet["checks"]["unit-tests"]["argv"],
            [sys.executable, "-c", "print('hello')"],
        )

    def test_failed_command_is_a_blocker_with_captured_output(self) -> None:
        packet = self.run_checks(
            [
                {
                    "id": "failing",
                    "argv": [sys.executable, "-c", "import sys; print('bad'); sys.exit(3)"],
                }
            ]
        )

        self.assertEqual(packet["status"], "blocked")
        self.assertEqual(packet["checks"]["failing"]["state"], "failed")
        self.assertEqual(packet["checks"]["failing"]["exit_code"], 3)
        self.assertEqual(packet["blockers"][0]["code"], "COMMAND_FAILED")
        self.assertIn("bad", (self.work / "evidence.json.failing.stdout.log").read_text())

    def test_timeout_is_blocked_not_passed(self) -> None:
        packet = self.run_checks(
            [
                {
                    "id": "slow",
                    "argv": [sys.executable, "-c", "import time; time.sleep(2)"],
                    "timeout_seconds": 0.2,
                }
            ]
        )

        self.assertEqual(packet["status"], "blocked")
        self.assertEqual(packet["checks"]["slow"]["state"], "blocked")
        self.assertTrue(packet["checks"]["slow"]["timed_out"])
        self.assertEqual(packet["blockers"][0]["code"], "COMMAND_TIMEOUT")

    def test_source_change_during_run_makes_results_stale(self) -> None:
        code = "from pathlib import Path; Path('changed.txt').write_text('changed')"
        packet = self.run_checks([{"id": "mutate", "argv": [sys.executable, "-c", code]}])

        self.assertEqual(packet["status"], "blocked")
        self.assertIn("SOURCE_CHANGED_DURING_RUN", {item["code"] for item in packet["blockers"]})
        self.assertEqual(packet["checks"]["mutate"]["state"], "stale")
        self.assertNotEqual(
            packet["details"]["source_before"]["digest"],
            packet["details"]["source_after"]["digest"],
        )

    def test_check_current_detects_a_later_source_change(self) -> None:
        packet = self.run_checks(
            [{"id": "unit-tests", "argv": [sys.executable, "-c", "raise SystemExit(0)"]}]
        )
        self.assertEqual(check_current(packet, self.root), [])

        (self.root / "code.py").write_text("print('changed')\n", encoding="utf-8")
        self.assertTrue(check_current(packet, self.root))

    def test_argv_is_not_shell_expanded(self) -> None:
        literal = "$(echo should-not-run)"
        packet = self.run_checks(
            [
                {
                    "id": "literal",
                    "argv": [sys.executable, "-c", "import sys; print(sys.argv[1])", literal],
                }
            ]
        )
        self.assertEqual(packet["status"], "passed")
        output = (self.work / "evidence.json.literal.stdout.log").read_text()
        self.assertIn(literal, output)

    def test_plan_with_cwd_outside_repository_is_rejected(self) -> None:
        for bad_timeout in (float("nan"), float("inf"), 10**1000):
            path = self.write_plan(
                [
                    {
                        "id": "bad-timeout",
                        "argv": [sys.executable, "-c", "pass"],
                        "timeout_seconds": bad_timeout,
                    }
                ]
            )
            with self.subTest(timeout=repr(bad_timeout)), self.assertRaises(PlanError):
                load_plan(path)

    def test_duplicate_check_ids_are_rejected(self) -> None:
        path = self.write_plan(
            [
                {"id": "same", "argv": [sys.executable, "-c", "pass"]},
                {"id": "same", "argv": [sys.executable, "-c", "pass"]},
            ]
        )
        with self.assertRaises(PlanError):
            load_plan(path)

    def test_invalid_plan_returns_usage_exit(self) -> None:
        path = self.write_plan([])
        stdout = StringIO()
        with redirect_stdout(stdout):
            result = main(
                [
                    "--root",
                    str(self.root),
                    "--plan",
                    str(path),
                    "--output",
                    str(self.work / "evidence.json"),
                ]
            )
        self.assertEqual(result, 2)
        self.assertEqual(json.loads(stdout.getvalue())["status"], "blocked")

    def test_unignored_output_is_rejected_before_any_command_runs(self) -> None:
        (self.root / ".gitignore").unlink()
        self.git("add", "-A")
        self.git("commit", "-qm", "remove ignore")
        self.write_plan(
            [
                {
                    "id": "must-not-run",
                    "argv": [
                        sys.executable,
                        "-c",
                        "from pathlib import Path; Path('executed.txt').write_text('x')",
                    ],
                }
            ]
        )
        with self.assertRaises(PlanError):
            run_plan(self.root, self.work / "plan.json", self.work / "evidence.json")
        self.assertFalse((self.root / "executed.txt").exists())

    def test_bad_cwd_is_rejected_before_any_command_runs(self) -> None:
        self.write_plan(
            [
                {
                    "id": "first",
                    "argv": [
                        sys.executable,
                        "-c",
                        "from pathlib import Path; Path('ran.txt').write_text('x')",
                    ],
                },
                {"id": "second", "argv": [sys.executable, "-c", "pass"], "cwd": ".."},
            ]
        )
        with self.assertRaises(PlanError):
            run_plan(self.root, self.work / "plan.json", self.work / "evidence.json")
        self.assertFalse((self.root / "ran.txt").exists())

    def test_schema_version_bool_and_nonfinite_timeout_are_rejected(self) -> None:
        path = self.work / "bad-version.json"
        path.write_text(json.dumps({"schema_version": True, "checks": []}), encoding="utf-8")
        with self.assertRaises(PlanError):
            load_plan(path)
        path = self.write_plan(
            [
                {
                    "id": "bad-timeout",
                    "argv": [sys.executable, "-c", "pass"],
                    "timeout_seconds": float("nan"),
                }
            ]
        )
        with self.assertRaises(PlanError):
            load_plan(path)

    def test_evidence_hashes_match_written_logs(self) -> None:
        packet = self.run_checks([{"id": "hash", "argv": [sys.executable, "-c", "print('x')"]}])
        first = packet["evidence"][0]
        digest = hashlib.sha256((self.work / "evidence.json.hash.stdout.log").read_bytes())
        self.assertEqual(first["sha256"], digest.hexdigest())


if __name__ == "__main__":
    unittest.main()
