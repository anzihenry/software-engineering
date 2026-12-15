"""Evaluate release-health observations against caller-supplied thresholds.

This is a deterministic threshold/window/sample evaluator.  It only evaluates
observations supplied by the caller: it does not collect metrics, validate
their provenance, authorize a release, pause a rollout, or roll back.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from datetime import UTC, datetime
from pathlib import Path

from scripts.evidence_contract import ContractError, blocker, build_packet
from scripts.source_state import source_state

TOOL = "release-health"
PLAN_SCHEMA_VERSION = 1
METRIC_ID = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
VERDICTS = frozenset({"passed", "observe", "abnormal", "indeterminate"})


class HealthPlanError(ValueError):
    """The health observation document is malformed."""


def _number(value: object, label: str, *, allow_none: bool = False) -> float | None:
    if value is None and allow_none:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise HealthPlanError(f"{label} must be a number")
    try:
        number = float(value)
    except OverflowError as error:
        raise HealthPlanError(f"{label} must be finite") from error
    if not math.isfinite(number):
        raise HealthPlanError(f"{label} must be finite")
    return number


def _count(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise HealthPlanError(f"{label} must be a non-negative integer")
    return value


def load_health(path: Path) -> dict[str, object]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise HealthPlanError(f"cannot read health document: {error}") from error
    return parse_health(data)


def parse_health(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise HealthPlanError("health document must be an object")
    if set(value) != {"schema_version", "scope", "metrics"}:
        raise HealthPlanError(
            "health document must contain exactly schema_version, scope and metrics"
        )
    if type(value.get("schema_version")) is not int or value["schema_version"] != 1:
        raise HealthPlanError("health document schema_version must be integer 1")
    if not isinstance(value.get("scope"), str) or not value["scope"].strip():
        raise HealthPlanError("health document scope must be non-empty")
    metrics = value.get("metrics")
    if not isinstance(metrics, list) or not metrics:
        raise HealthPlanError("health document needs a non-empty metrics list")
    ids: set[str] = set()
    for index, metric in enumerate(metrics):
        label = f"metrics[{index}]"
        if not isinstance(metric, dict):
            raise HealthPlanError(f"{label} must be an object")
        identifier = metric.get("id")
        if not isinstance(identifier, str) or METRIC_ID.fullmatch(identifier) is None:
            raise HealthPlanError(f"{label}.id must be a lower-case metric id")
        if identifier in ids:
            raise HealthPlanError(f"duplicate metric id {identifier!r}")
        ids.add(identifier)
        if not isinstance(metric.get("source"), str) or not metric["source"].strip():
            raise HealthPlanError(f"{label}.source must be non-empty")
        operator = metric.get("operator")
        if not isinstance(operator, str) or operator not in {"max", "min"}:
            raise HealthPlanError(f"{label}.operator must be max or min")
        _number(metric.get("threshold"), f"{label}.threshold")
        _number(metric.get("value"), f"{label}.value", allow_none=True)
        _count(metric.get("samples"), f"{label}.samples")
        required_samples = _count(metric.get("required_samples"), f"{label}.required_samples")
        if required_samples <= 0:
            raise HealthPlanError(f"{label}.required_samples must be positive")
        window = _number(metric.get("window_seconds"), f"{label}.window_seconds")
        required_window = _number(
            metric.get("required_window_seconds"), f"{label}.required_window_seconds"
        )
        if window is None or window <= 0 or required_window is None or required_window <= 0:
            raise HealthPlanError(f"{label} windows must be positive")
    return value


def evaluate_health(
    root: Path,
    document: dict[str, object],
    *,
    observed_at: datetime | None = None,
) -> dict[str, object]:
    """Return one evidence packet plus a details.verdict of four health classes."""
    data = parse_health(document)
    state = source_state(root)
    metrics = data["metrics"]
    assert isinstance(metrics, list)
    checks: dict[str, dict[str, object]] = {}
    blockers: list[dict[str, str]] = []
    verdict_parts: list[str] = []

    for metric in metrics:
        assert isinstance(metric, dict)
        identifier = str(metric["id"])
        check = f"release.metric.{identifier}"
        value = metric.get("value")
        samples = int(metric["samples"])
        required_samples = int(metric["required_samples"])
        window = float(metric["window_seconds"])
        required_window = float(metric["required_window_seconds"])
        threshold = float(metric["threshold"])
        operator = metric["operator"]
        enough_samples = samples >= required_samples
        enough_window = window >= required_window

        if value is None:
            checks[check] = {"state": "blocked", "reason": "observation is missing"}
            blockers.append(
                blocker(
                    "HEALTH_DATA_UNAVAILABLE",
                    f"metric {identifier} has no observation",
                    check=check,
                )
            )
            verdict_parts.append("indeterminate")
            continue
        observed = float(value)
        violated = observed > threshold if operator == "max" else observed < threshold
        if violated:
            checks[check] = {
                "state": "failed",
                "reason": f"observed {observed:g} violates {operator} {threshold:g}",
                "observed": observed,
                "threshold": threshold,
                "operator": operator,
            }
            blockers.append(
                blocker(
                    "HEALTH_THRESHOLD_VIOLATION",
                    f"metric {identifier} violates its threshold",
                    check=check,
                )
            )
            verdict_parts.append("abnormal")
            continue
        if not enough_samples:
            checks[check] = {
                "state": "not-run",
                "reason": f"samples {samples} below required {required_samples}",
                "observed": observed,
                "samples": samples,
                "required_samples": required_samples,
            }
            blockers.append(
                blocker(
                    "HEALTH_SAMPLE_INSUFFICIENT",
                    f"metric {identifier} has too few samples",
                    check=check,
                )
            )
            verdict_parts.append("observe")
            continue
        if not enough_window:
            checks[check] = {
                "state": "not-run",
                "reason": f"window {window:g}s below required {required_window:g}s",
                "observed": observed,
                "window_seconds": window,
                "required_window_seconds": required_window,
            }
            blockers.append(
                blocker(
                    "HEALTH_WINDOW_INSUFFICIENT",
                    f"metric {identifier} window is too short",
                    check=check,
                )
            )
            verdict_parts.append("observe")
            continue
        checks[check] = {
            "state": "passed",
            "reason": f"observed {observed:g} satisfies {operator} {threshold:g}",
            "observed": observed,
            "threshold": threshold,
            "operator": operator,
            "samples": samples,
            "window_seconds": window,
        }

    if "abnormal" in verdict_parts:
        verdict = "abnormal"
    elif "indeterminate" in verdict_parts:
        verdict = "indeterminate"
    elif "observe" in verdict_parts:
        verdict = "observe"
    else:
        verdict = "passed"
    assert verdict in VERDICTS

    return build_packet(
        tool=TOOL,
        stage="06",
        scope=str(data["scope"]),
        source_version=str(state["digest"]),
        checks=checks,
        blockers=blockers,
        details={
            "verdict": verdict,
            "metrics": len(metrics),
            "source_commit": state["commit"],
            "meaning": (
                "threshold/window/sample evaluation of supplied observations only; "
                "no rollout action"
            ),
        },
        observed_at=observed_at,
    )


def parse_args(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--health", type=Path, required=True)
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    args = parse_args(arguments)
    try:
        packet = evaluate_health(args.root, load_health(args.health), observed_at=datetime.now(UTC))
    except (HealthPlanError, ContractError) as error:
        print(
            json.dumps(
                {"tool": TOOL, "status": "blocked", "error": str(error)},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 2
    print(json.dumps(packet, ensure_ascii=False, indent=2))
    return 0 if packet["details"]["verdict"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
