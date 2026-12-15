"""Shared machine contract for stage 03-06 evidence packets.

A packet is the deterministic outcome of one local check or collector.  It is
evidence only: no field here approves a gate, grants authority, or changes a
lifecycle state.  Callers may project selected checks into the existing
quality_gate policy vocabulary; the six check states are shared with that tool.

Required top-level fields:
    schema_version  integer 1
    tool            stable CLI/tool id (lower-case hyphenated)
    stage           one of 03, 04, 05, 06
    scope           non-empty scope of the observation
    source_version  40-hex commit or 64-hex content digest
    observed_at     ISO 8601 timestamp with timezone
    status          "blocked" when blockers exist, otherwise "passed"
    checks          mapping of check id to {"state": ..., "reason": ...}
    blockers        list of {"code": UPPER_SNAKE, "message": ...}

Optional fields: warnings (same shape as blockers), evidence (list with path
and sha256), details (tool-specific facts).  Additional keys inside check or
evidence entries are allowed so tools can retain measured values without
weakening validation.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

from scripts.quality_gate import STATES

SCHEMA_VERSION = 1
STAGES = frozenset({"03", "04", "05", "06"})
SIX_STATES = frozenset(STATES)
BLOCKER_CODE = re.compile(r"^[A-Z][A-Z0-9_]*$")
TOOL_ID = re.compile(r"^[a-z][a-z0-9-]*$")
SOURCE_VERSION = re.compile(r"^[a-f0-9]{40}$|^[a-f0-9]{64}$")
SHA256 = re.compile(r"^[a-f0-9]{64}$")


class ContractError(ValueError):
    """The caller supplied a packet that does not satisfy the shared contract."""


def timestamp(value: datetime | None = None) -> str:
    """Return an ISO 8601 UTC timestamp accepted by the evidence contract."""
    moment = value or datetime.now(UTC)
    if moment.tzinfo is None:
        raise ValueError("observed_at requires a timezone")
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def blocker(code: str, message: str, *, check: str | None = None) -> dict[str, str]:
    """Build one stable blocking issue; callers should reuse its exact code."""
    item = {"code": code, "message": message}
    if check is not None:
        item["check"] = check
    return item


def build_packet(
    *,
    tool: str,
    stage: str,
    scope: str,
    source_version: str,
    checks: Mapping[str, object],
    blockers: Sequence[Mapping[str, object]] = (),
    warnings: Sequence[Mapping[str, object]] = (),
    evidence: Sequence[Mapping[str, object]] = (),
    details: Mapping[str, object] | None = None,
    observed_at: datetime | None = None,
) -> dict[str, object]:
    """Create and validate a packet, deriving status from blockers only."""
    packet: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "tool": tool,
        "stage": stage,
        "scope": scope,
        "source_version": source_version,
        "observed_at": timestamp(observed_at),
        "status": "blocked" if blockers else "passed",
        "checks": {key: dict(value) for key, value in checks.items()},
        "blockers": [dict(item) for item in blockers],
        "warnings": [dict(item) for item in warnings],
        "evidence": [dict(item) for item in evidence],
    }
    if details is not None:
        packet["details"] = dict(details)
    errors = validate_packet(packet)
    if errors:
        raise ContractError("; ".join(errors))
    return packet


def _nonempty_string(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _validate_issue(item: object, label: str, errors: list[str], check_names: set[str]) -> None:
    if not isinstance(item, Mapping):
        errors.append(f"{label} must be an object")
        return
    code = item.get("code")
    if not isinstance(code, str) or BLOCKER_CODE.fullmatch(code) is None:
        errors.append(f"{label}.code must be UPPER_SNAKE")
    if not _nonempty_string(item.get("message")):
        errors.append(f"{label}.message must be non-empty")
    check = item.get("check")
    if check is not None and (not isinstance(check, str) or check not in check_names):
        errors.append(f"{label}.check must name an existing check")


def validate_packet(value: object) -> list[str]:
    """Return structural errors; an empty list means the contract is satisfied."""
    errors: list[str] = []
    if not isinstance(value, Mapping):
        return ["packet must be an object"]

    if type(value.get("schema_version")) is not int or value.get("schema_version") != 1:
        errors.append("schema_version must be integer 1")
    tool = value.get("tool")
    if not isinstance(tool, str) or TOOL_ID.fullmatch(tool) is None:
        errors.append("tool must be lower-case hyphenated")
    stage = value.get("stage")
    if not isinstance(stage, str) or stage not in STAGES:
        errors.append("stage must be one of 03, 04, 05, 06")
    if not _nonempty_string(value.get("scope")):
        errors.append("scope must be non-empty")
    source_version = value.get("source_version")
    if not isinstance(source_version, str) or SOURCE_VERSION.fullmatch(source_version) is None:
        errors.append("source_version must be a 40 or 64 character lower-case hex digest")

    observed = value.get("observed_at")
    if not isinstance(observed, str):
        errors.append("observed_at must be a timezone-qualified ISO 8601 string")
    else:
        try:
            if datetime.fromisoformat(observed).utcoffset() is None:
                errors.append("observed_at requires timezone")
        except ValueError:
            errors.append("observed_at is not ISO 8601")

    checks = value.get("checks")
    check_names: set[str] = set()
    if not isinstance(checks, Mapping) or not checks:
        errors.append("checks must be a non-empty object")
    else:
        check_names = {str(name) for name in checks}
        for name, item in checks.items():
            if not _nonempty_string(name):
                errors.append("check id must be non-empty")
            if not isinstance(item, Mapping):
                errors.append(f"check {name} must be an object")
                continue
            state = item.get("state")
            if not isinstance(state, str) or state not in SIX_STATES:
                errors.append(f"check {name} has an invalid state")
                continue
            if state == "not-applicable" and (
                not _nonempty_string(item.get("reason")) or not _nonempty_string(item.get("basis"))
            ):
                errors.append(f"check {name} requires reason and basis for not-applicable")
            if state in {"failed", "blocked", "stale"} and not _nonempty_string(item.get("reason")):
                errors.append(f"check {name} requires a reason for {state}")

    blockers = value.get("blockers")
    if not isinstance(blockers, list):
        errors.append("blockers must be a list")
        blockers = []
    for index, item in enumerate(blockers):
        _validate_issue(item, f"blockers[{index}]", errors, check_names)

    warnings = value.get("warnings", [])
    if not isinstance(warnings, list):
        errors.append("warnings must be a list")
        warnings = []
    for index, item in enumerate(warnings):
        _validate_issue(item, f"warnings[{index}]", errors, check_names)

    status = value.get("status")
    expected_status = "blocked" if blockers else "passed"
    if status != expected_status:
        errors.append(f"status must be {expected_status!r} for the supplied blockers")

    evidence = value.get("evidence", [])
    if not isinstance(evidence, list):
        errors.append("evidence must be a list")
    else:
        for index, item in enumerate(evidence):
            label = f"evidence[{index}]"
            if not isinstance(item, Mapping):
                errors.append(f"{label} must be an object")
                continue
            if not _nonempty_string(item.get("path")):
                errors.append(f"{label}.path must be non-empty")
            sha = item.get("sha256")
            if not isinstance(sha, str) or SHA256.fullmatch(sha) is None:
                errors.append(f"{label}.sha256 must be 64 lower-case hex")

    details = value.get("details")
    if details is not None and not isinstance(details, Mapping):
        errors.append("details must be an object when present")
    return errors


def read_packet(path: Path) -> dict[str, object]:
    """Read and validate a JSON packet from disk."""
    value = json.loads(path.read_text(encoding="utf-8"))
    errors = validate_packet(value)
    if errors:
        raise ContractError("; ".join(errors))
    return value


def write_packet(path: Path, packet: Mapping[str, object]) -> None:
    """Validate before writing a JSON packet with stable, readable formatting."""
    errors = validate_packet(packet)
    if errors:
        raise ContractError("; ".join(errors))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
