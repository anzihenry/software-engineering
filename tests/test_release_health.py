from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path

from scripts.release_health import HealthPlanError, evaluate_health, main, parse_health


def health(metrics: list[dict[str, object]] | None = None) -> dict[str, object]:
    if metrics is None:
        metrics = [metric()]
    return {"schema_version": 1, "scope": "release v1.2.0 batch 1", "metrics": metrics}


def metric(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "id": "error-rate",
        "source": "metrics dashboard query",
        "operator": "max",
        "threshold": 0.01,
        "value": 0.004,
        "samples": 1200,
        "required_samples": 1000,
        "window_seconds": 600,
        "required_window_seconds": 600,
    }
    data.update(overrides)
    return data


class ReleaseHealthTests(unittest.TestCase):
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

    def evaluate(self, doc: dict[str, object]) -> dict[str, object]:
        return evaluate_health(self.root, doc, observed_at=datetime(2026, 12, 16, tzinfo=UTC))

    def test_all_metrics_pass(self) -> None:
        packet = self.evaluate(health())
        self.assertEqual(packet["status"], "passed")
        self.assertEqual(packet["details"]["verdict"], "passed")
        self.assertEqual(packet["checks"]["release.metric.error-rate"]["state"], "passed")

    def test_threshold_violation_is_abnormal(self) -> None:
        packet = self.evaluate(health([metric(value=0.02)]))
        self.assertEqual(packet["details"]["verdict"], "abnormal")
        self.assertEqual(packet["status"], "blocked")
        self.assertIn("HEALTH_THRESHOLD_VIOLATION", {item["code"] for item in packet["blockers"]})

    def test_min_operator_passes_at_or_above_threshold(self) -> None:
        doc = health([metric(operator="min", threshold=0.99, value=0.995)])
        self.assertEqual(self.evaluate(doc)["details"]["verdict"], "passed")
        doc = health([metric(operator="min", threshold=0.99, value=0.98)])
        self.assertEqual(self.evaluate(doc)["details"]["verdict"], "abnormal")

    def test_insufficient_samples_or_window_observes(self) -> None:
        packet = self.evaluate(health([metric(samples=12)]))
        self.assertEqual(packet["details"]["verdict"], "observe")
        self.assertIn("HEALTH_SAMPLE_INSUFFICIENT", {item["code"] for item in packet["blockers"]})

        packet = self.evaluate(health([metric(window_seconds=60)]))
        self.assertEqual(packet["details"]["verdict"], "observe")
        self.assertIn("HEALTH_WINDOW_INSUFFICIENT", {item["code"] for item in packet["blockers"]})

    def test_missing_value_is_indeterminate(self) -> None:
        packet = self.evaluate(health([metric(value=None)]))
        self.assertEqual(packet["details"]["verdict"], "indeterminate")
        self.assertIn("HEALTH_DATA_UNAVAILABLE", {item["code"] for item in packet["blockers"]})

    def test_abnormal_outranks_indeterminate_and_observe(self) -> None:
        doc = health(
            [metric(value=None), metric(id="latency", value=999.0), metric(id="other", samples=1)]
        )
        self.assertEqual(self.evaluate(doc)["details"]["verdict"], "abnormal")

    def test_malformed_health_document_is_a_plan_error(self) -> None:
        for bad in (
            {"schema_version": True, "scope": "x", "metrics": [metric()]},
            {"schema_version": 1, "scope": "x", "metrics": []},
            health([metric(id="bad id")]),
            health([metric(id="a"), metric(id="a")]),
            health([metric(operator="between")]),
            health([metric(value=float("nan"))]),
            health([metric(samples=-1)]),
            health([metric(required_samples=0)]),
            health([metric(window_seconds=0)]),
            health([metric(required_window_seconds=-1)]),
            health([metric(operator=[])]),
            health([metric(operator={})]),
            {"schema_version": 1, "scope": "x", "metrics": [metric()], "unexpected": 1},
        ):
            with self.subTest(bad=bad), self.assertRaises(HealthPlanError):
                parse_health(bad)

    def test_cli_returns_one_for_nonpassed_verdict_and_zero_for_passed(self) -> None:
        path = self.root / "health.json"
        path.write_text(json.dumps(health()), encoding="utf-8")
        stdout = StringIO()
        with redirect_stdout(stdout):
            result = main(["--root", str(self.root), "--health", str(path)])
        self.assertEqual(result, 0)
        self.assertEqual(json.loads(stdout.getvalue())["details"]["verdict"], "passed")

        path.write_text(json.dumps(health([metric(value=1.0)])), encoding="utf-8")
        stdout = StringIO()
        with redirect_stdout(stdout):
            result = main(["--root", str(self.root), "--health", str(path)])
        self.assertEqual(result, 1)
        self.assertEqual(json.loads(stdout.getvalue())["details"]["verdict"], "abnormal")

        path.write_text("{bad", encoding="utf-8")
        stdout = StringIO()
        with redirect_stdout(stdout):
            result = main(["--root", str(self.root), "--health", str(path)])
        self.assertEqual(result, 2)


if __name__ == "__main__":
    unittest.main()
