from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from scripts.branch_preflight import collect, main
from scripts.evidence_contract import ContractError
from scripts.source_state import source_state

ROOT = Path(__file__).resolve().parents[1]


class BranchPreflightTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Fixture")
        (self.root / "code.py").write_text("print('first')\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.git("branch", "-m", "main")

    def git(self, *arguments: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.root), *arguments],
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def test_default_branch_is_a_blocker(self) -> None:
        packet = collect(self.root, default_branch="main")

        self.assertEqual(packet["status"], "blocked")
        codes = {item["code"] for item in packet["blockers"]}
        self.assertIn("ON_DEFAULT_BRANCH", codes)

    def test_unknown_default_branch_fails_closed(self) -> None:
        self.git("switch", "-q", "-c", "feature/demo")
        packet = collect(self.root)

        self.assertEqual(packet["status"], "blocked")
        self.assertEqual(packet["blockers"][0]["code"], "DEFAULT_BRANCH_UNKNOWN")

    def test_task_branch_without_upstream_is_ready_with_warning(self) -> None:
        self.git("switch", "-q", "-c", "feature/demo")
        packet = collect(self.root, default_branch="main")

        self.assertEqual(packet["status"], "passed")
        self.assertEqual({item["code"] for item in packet["warnings"]}, {"NO_UPSTREAM"})
        self.assertEqual(packet["checks"]["branch.not-default"]["state"], "passed")

    def test_dirty_worktree_is_warning_unless_clean_is_required(self) -> None:
        self.git("switch", "-q", "-c", "feature/demo")
        (self.root / "code.py").write_text("print('changed')\n", encoding="utf-8")

        packet = collect(self.root, default_branch="main")
        self.assertEqual(packet["status"], "passed")
        self.assertIn("WORKTREE_DIRTY", {item["code"] for item in packet["warnings"]})

        packet = collect(self.root, default_branch="main", require_clean=True)
        self.assertEqual(packet["status"], "blocked")
        self.assertIn("WORKTREE_DIRTY", {item["code"] for item in packet["blockers"]})

    def test_detached_head_is_a_blocker(self) -> None:
        self.git("switch", "-q", "--detach", "HEAD")
        packet = collect(self.root, default_branch="main")

        self.assertEqual(packet["status"], "blocked")
        self.assertIn("HEAD_DETACHED", {item["code"] for item in packet["blockers"]})

    def test_operation_in_progress_is_a_blocker(self) -> None:
        self.git("switch", "-q", "-c", "feature/demo")
        git_dir = Path(self.git("rev-parse", "--absolute-git-dir").strip())
        (git_dir / "MERGE_HEAD").write_text("0" * 40, encoding="utf-8")
        packet = collect(self.root, default_branch="main")

        self.assertEqual(packet["status"], "blocked")
        self.assertIn("GIT_OPERATION_IN_PROGRESS", {item["code"] for item in packet["blockers"]})

    def test_source_digest_changes_with_worktree_content(self) -> None:
        first = source_state(self.root)
        (self.root / "code.py").write_text("print('other')\n", encoding="utf-8")
        second = source_state(self.root)

        self.assertFalse(first["dirty"])
        self.assertTrue(second["dirty"])
        self.assertNotEqual(first["digest"], second["digest"])
        self.assertEqual(len(str(second["digest"])), 64)

    def test_git_read_failure_returns_documented_blocker_codes(self) -> None:
        import scripts.branch_preflight as preflight

        self.git("switch", "-q", "-c", "feature/demo")
        cases = [
            (("status",), "GIT_STATUS_UNAVAILABLE", "git.status"),
            (
                ("rev-parse", "--absolute-git-dir"),
                "GIT_OPERATION_STATE_UNKNOWN",
                "git.operation",
            ),
            (("worktree", "list"), "GIT_WORKTREE_LIST_FAILED", "branch.worktree-isolation"),
        ]
        for prefix, code, check in cases:
            with self.subTest(code=code):
                real = preflight.run_git

                def fake(root: Path, *arguments: str, _real=real, _prefix=prefix):
                    if arguments[: len(_prefix)] == _prefix:
                        return subprocess.CompletedProcess(arguments, 1, b"", b"fatal")
                    return _real(root, *arguments)

                with patch.object(preflight, "run_git", side_effect=fake):
                    packet = collect(self.root, default_branch="main")
                self.assertEqual(packet["status"], "blocked")
                self.assertIn(code, {item["code"] for item in packet["blockers"]})
                self.assertEqual(packet["checks"][check]["state"], "blocked")

    def test_contract_error_from_source_state_returns_usage_json(self) -> None:
        stdout = StringIO()
        with (
            patch(
                "scripts.branch_preflight.source_state",
                side_effect=ContractError("unable to read untracked source file"),
            ),
            redirect_stdout(stdout),
        ):
            result = main(["--root", str(self.root), "--default-branch", "main"])

        self.assertEqual(result, 2)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["tool"], "branch-preflight")
        self.assertEqual(payload["status"], "blocked")
        self.assertIn("unable to read", payload["error"])

    def test_cli_returns_nonzero_and_json_for_a_blocker(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "scripts.branch_preflight",
                "--root",
                str(self.root),
                "--default-branch",
                "main",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("ON_DEFAULT_BRANCH", json.loads(result.stdout)["blockers"][0]["code"])

    def test_cli_non_repository_is_usage_error(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "scripts.branch_preflight",
                "--root",
                directory.name,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["blockers"][0]["code"], "NOT_A_GIT_REPOSITORY")

    def test_observed_at_has_timezone(self) -> None:
        packet = collect(
            self.root,
            default_branch="main",
            observed_at=datetime(2026, 12, 16, tzinfo=UTC),
        )
        self.assertEqual(packet["observed_at"], "2026-12-16T00:00:00Z")


if __name__ == "__main__":
    unittest.main()
