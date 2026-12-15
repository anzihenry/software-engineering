from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path

from scripts.verification_plan import PlanError, evaluate_plan, load_plan, main


def valid_plan() -> dict[str, object]:
    return {
        "schema_version": 1,
        "scope": "add search",
        "requirements": [
            {"id": "AC-1", "kind": "acceptance", "source": "requirements.md#AC-1"},
            {"id": "RISK-1", "kind": "risk", "source": "risk-register.md#R-1"},
        ],
        "checks": [
            {
                "id": "VER-1",
                "covers": ["AC-1"],
                "node": "04",
                "scenario": "normal search returns matching rows",
                "method": "python -m unittest tests.test_search",
                "environment": "local Python 3.14",
                "criterion": "the search acceptance test passes",
                "owner": "implementation-lead",
                "evidence": "unittest report",
                "failure_stop": "fix before handoff",
            },
            {
                "id": "VER-2",
                "covers": ["RISK-1"],
                "node": "05",
                "scenario": "boundary query under malformed input",
                "method": "contract test",
                "environment": "isolated fixture",
                "criterion": "no 500 for malformed query",
                "owner": "quality-lead",
                "evidence": "HTTP transcript",
                "failure_stop": "block merge",
            },
        ],
    }


class VerificationPlanTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        subprocess.run(["git", "-C", str(self.root), "init", "-q"], check=True)
        subprocess.run(
            ["git", "-C", str(self.root), "config", "user.email", "fixture@example.invalid"],
            check=True,
        )
        subprocess.run(["git", "-C", str(self.root), "config", "user.name", "Fixture"], check=True)
        (self.root / "code.py").write_text("print('ok')\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.root), "commit", "-qm", "baseline"], check=True)

    def test_fully_covered_plan_passes_structure_only(self) -> None:
        packet = evaluate_plan(
            self.root, valid_plan(), observed_at=datetime(2026, 12, 16, tzinfo=UTC)
        )
        self.assertEqual(packet["status"], "passed")
        self.assertEqual(packet["stage"], "03")
        self.assertEqual(packet["checks"]["verification.coverage"]["state"], "passed")
        self.assertEqual(packet["checks"]["verification.references"]["state"], "passed")
        self.assertIn("no check was run", packet["details"]["meaning"])

    def test_missing_coverage_is_a_blocker(self) -> None:
        plan = valid_plan()
        plan["checks"][1]["covers"] = ["AC-1"]
        packet = evaluate_plan(self.root, plan)
        self.assertEqual(packet["status"], "blocked")
        self.assertEqual(packet["checks"]["verification.coverage"]["state"], "failed")
        self.assertEqual(
            [item["code"] for item in packet["blockers"]],
            ["VERIFICATION_COVERAGE_MISSING"],
        )
        self.assertEqual(packet["details"]["uncovered"], ["RISK-1"])

    def test_unknown_requirement_reference_is_a_blocker(self) -> None:
        plan = valid_plan()
        plan["checks"][0]["covers"] = ["AC-1", "AC-MISSING"]
        packet = evaluate_plan(self.root, plan)
        self.assertEqual(packet["status"], "blocked")
        self.assertEqual(packet["checks"]["verification.references"]["state"], "failed")
        self.assertIn(
            "VERIFICATION_UNKNOWN_REQUIREMENT", {item["code"] for item in packet["blockers"]}
        )

    def test_check_does_not_execute_its_method(self) -> None:
        plan = valid_plan()
        plan["checks"][0]["method"] = "python -c \"open('should-not-exist', 'w')\""
        evaluate_plan(self.root, plan)
        self.assertFalse((self.root / "should-not-exist").exists())

    def test_structural_problems_raise_plan_error(self) -> None:
        for mutate in (
            lambda p: p.update(schema_version=True),
            lambda p: p["requirements"][0].update(kind="other"),
            lambda p: p["checks"][0].update(node="09"),
            lambda p: p["checks"][0].pop("criterion"),
            lambda p: p["checks"].append(dict(p["checks"][0])),
        ):
            plan = valid_plan()
            mutate(plan)
            with self.subTest(), self.assertRaises(PlanError):
                from scripts.verification_plan import parse_plan

                parse_plan(plan)

    def test_non_string_kind_or_node_raises_plan_error(self) -> None:
        for field, value in (("kind", []), ("kind", {}), ("node", []), ("node", {})):
            plan = valid_plan()
            if field == "kind":
                plan["requirements"][0]["kind"] = value
            else:
                plan["checks"][0]["node"] = value
            with self.subTest(field=field, value=value), self.assertRaises(PlanError):
                evaluate_plan(self.root, plan)

    def test_main_returns_one_for_coverage_block_and_two_for_bad_plan(self) -> None:
        plan = valid_plan()
        plan["checks"][1]["covers"] = ["AC-1"]
        path = self.root / "verify.json"
        path.write_text(json.dumps(plan), encoding="utf-8")
        stdout = StringIO()
        with redirect_stdout(stdout):
            result = main(["--root", str(self.root), "--plan", str(path)])
        self.assertEqual(result, 1)
        self.assertEqual(json.loads(stdout.getvalue())["status"], "blocked")

        path.write_text("{not json", encoding="utf-8")
        stdout = StringIO()
        with redirect_stdout(stdout):
            result = main(["--root", str(self.root), "--plan", str(path)])
        self.assertEqual(result, 2)
        self.assertEqual(json.loads(stdout.getvalue())["tool"], "verification-plan")

    def test_load_plan_reads_a_file(self) -> None:
        path = self.root / "verify.json"
        path.write_text(json.dumps(valid_plan()), encoding="utf-8")
        self.assertEqual(load_plan(path), valid_plan())


if __name__ == "__main__":
    unittest.main()
