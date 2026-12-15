"""Check a structured stage 03 verification plan for coverage and traceability.

This checks plan structure only: every acceptance/risk item has at least one
verification entry and every reference is known.  It never executes a check,
never changes a plan, and never treats structural coverage as a passing test or
an approval to implement.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from scripts.evidence_contract import ContractError, blocker, build_packet
from scripts.source_state import source_state

TOOL = "verification-plan"
PLAN_SCHEMA_VERSION = 1
ID = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*$")
KINDS = frozenset({"acceptance", "risk"})
NODES = frozenset({"03", "04", "05", "06"})
CHECK_FIELDS = (
    "scenario",
    "method",
    "environment",
    "criterion",
    "owner",
    "evidence",
    "failure_stop",
)


class PlanError(ValueError):
    """The verification plan is malformed."""


def _nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def parse_plan(value: object) -> dict[str, object]:
    """Validate the static plan shape; coverage problems remain evidence blockers."""
    if not isinstance(value, dict):
        raise PlanError("verification plan must be an object")
    if (
        type(value.get("schema_version")) is not int
        or value["schema_version"] != PLAN_SCHEMA_VERSION
    ):
        raise PlanError("verification plan schema_version must be integer 1")
    if not _nonempty(value.get("scope")):
        raise PlanError("verification plan scope must be non-empty")
    requirements = value.get("requirements")
    if not isinstance(requirements, list) or not requirements:
        raise PlanError("verification plan needs a non-empty requirements list")
    requirement_ids: set[str] = set()
    for index, item in enumerate(requirements):
        label = f"requirements[{index}]"
        if not isinstance(item, dict):
            raise PlanError(f"{label} must be an object")
        identifier = item.get("id")
        if not isinstance(identifier, str) or ID.fullmatch(identifier) is None:
            raise PlanError(f"{label}.id is not a valid identifier")
        if identifier in requirement_ids:
            raise PlanError(f"duplicate requirement id {identifier!r}")
        requirement_ids.add(identifier)
        kind = item.get("kind")
        if not isinstance(kind, str) or kind not in KINDS:
            raise PlanError(f"{label}.kind must be acceptance or risk")
        if not _nonempty(item.get("source")):
            raise PlanError(f"{label}.source must be non-empty")

    checks = value.get("checks")
    if not isinstance(checks, list) or not checks:
        raise PlanError("verification plan needs a non-empty checks list")
    check_ids: set[str] = set()
    for index, item in enumerate(checks):
        label = f"checks[{index}]"
        if not isinstance(item, dict):
            raise PlanError(f"{label} must be an object")
        identifier = item.get("id")
        if not isinstance(identifier, str) or ID.fullmatch(identifier) is None:
            raise PlanError(f"{label}.id is not a valid identifier")
        if identifier in check_ids:
            raise PlanError(f"duplicate check id {identifier!r}")
        check_ids.add(identifier)
        covers = item.get("covers")
        if (
            not isinstance(covers, list)
            or not covers
            or not all(isinstance(entry, str) and entry for entry in covers)
        ):
            raise PlanError(f"{label}.covers must be a non-empty requirement ID list")
        node = item.get("node")
        if not isinstance(node, str) or node not in NODES:
            raise PlanError(f"{label}.node must be one of 03, 04, 05, 06")
        for field in CHECK_FIELDS:
            if not _nonempty(item.get(field)):
                raise PlanError(f"{label}.{field} must be non-empty")
    return value


def load_plan(path: Path) -> dict[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PlanError(f"cannot read verification plan: {error}") from error
    return parse_plan(value)


def evaluate_plan(
    root: Path, plan: dict[str, object], *, observed_at: datetime | None = None
) -> dict[str, object]:
    """Return an evidence packet reporting coverage gaps as blockers."""
    data = parse_plan(plan)
    state = source_state(root)
    requirements = data["requirements"]
    checks = data["checks"]
    assert isinstance(requirements, list) and isinstance(checks, list)

    required_ids = {str(item["id"]) for item in requirements}
    covered: set[str] = set()
    unknown: list[list[str]] = []
    node_counts: dict[str, int] = {}
    for check in checks:
        assert isinstance(check, dict)
        node_counts[str(check["node"])] = node_counts.get(str(check["node"]), 0) + 1
        for reference in check["covers"]:
            if reference in required_ids:
                covered.add(reference)
            else:
                unknown.append([str(check["id"]), str(reference)])

    missing = sorted(required_ids - covered)
    blockers: list[dict[str, str]] = []
    checks_out: dict[str, dict[str, object]] = {}
    if missing:
        checks_out["verification.coverage"] = {
            "state": "failed",
            "reason": "requirements without any verification entry: " + ", ".join(missing),
        }
        for identifier in missing:
            blockers.append(
                blocker(
                    "VERIFICATION_COVERAGE_MISSING",
                    f"requirement {identifier} has no verification entry",
                    check="verification.coverage",
                )
            )
    else:
        checks_out["verification.coverage"] = {"state": "passed"}
    if unknown:
        checks_out["verification.references"] = {
            "state": "failed",
            "reason": "unknown requirement references: "
            + "; ".join(f"{check} -> {reference}" for check, reference in unknown),
        }
        for check_id, reference in unknown:
            blockers.append(
                blocker(
                    "VERIFICATION_UNKNOWN_REQUIREMENT",
                    f"verification check {check_id} references unknown requirement {reference}",
                    check="verification.references",
                )
            )
    else:
        checks_out["verification.references"] = {"state": "passed"}

    return build_packet(
        tool=TOOL,
        stage="03",
        scope=str(data["scope"]),
        source_version=str(state["digest"]),
        checks=checks_out,
        blockers=blockers,
        details={
            "commit": state["commit"],
            "requirements": len(requirements),
            "verification_checks": len(checks),
            "covered": sorted(covered),
            "uncovered": missing,
            "unknown_references": unknown,
            "checks_by_node": node_counts,
            "meaning": "plan structure and coverage only; no check was run",
        },
        observed_at=observed_at,
    )


def parse_args(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--plan", type=Path, required=True)
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    args = parse_args(arguments)
    try:
        packet = evaluate_plan(args.root, load_plan(args.plan), observed_at=datetime.now(UTC))
    except (PlanError, ContractError) as error:
        print(
            json.dumps(
                {"tool": TOOL, "status": "blocked", "error": str(error)},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 2
    print(json.dumps(packet, ensure_ascii=False, indent=2))
    return 1 if packet["status"] == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())
