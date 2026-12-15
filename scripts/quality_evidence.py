"""Run explicit local checks and emit a digest-bound evidence packet.

The runner never decides that a change is ready.  It executes exactly the
commands the caller supplies as argument arrays (never through a shell), keeps
raw stdout/stderr as hashed evidence, and reports command failures or a source
change during the run as blockers under the shared evidence contract.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import re
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from scripts.evidence_contract import (
    ContractError,
    blocker,
    build_packet,
    timestamp,
    write_packet,
)
from scripts.source_state import run_git, source_state

TOOL = "quality-evidence"
PLAN_SCHEMA_VERSION = 1
DEFAULT_TIMEOUT_SECONDS = 600.0
CHECK_ID = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


class PlanError(ValueError):
    """The local evidence plan is malformed or points outside the repository."""


@dataclass(frozen=True)
class CheckSpec:
    id: str
    argv: tuple[str, ...]
    cwd: str = "."
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS


def _positive_number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PlanError(f"{label} must be a positive finite number")
    try:
        number = float(value)
    except OverflowError as error:
        raise PlanError(f"{label} must be a positive finite number") from error
    if not math.isfinite(number) or number <= 0:
        raise PlanError(f"{label} must be a positive finite number")
    return number


def load_plan(path: Path) -> tuple[str | None, tuple[CheckSpec, ...]]:
    """Read the explicit command plan; every command is an argv array."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PlanError(f"cannot read evidence plan: {error}") from error
    if (
        not isinstance(data, dict)
        or type(data.get("schema_version")) is not int
        or data["schema_version"] != PLAN_SCHEMA_VERSION
    ):
        raise PlanError("evidence plan schema_version must be integer 1")
    raw_checks = data.get("checks")
    if not isinstance(raw_checks, list) or not raw_checks:
        raise PlanError("evidence plan needs a non-empty checks list")
    scope = data.get("scope")
    if scope is not None and (not isinstance(scope, str) or not scope.strip()):
        raise PlanError("scope must be a non-empty string when present")
    checks: list[CheckSpec] = []
    ids: set[str] = set()
    for index, raw in enumerate(raw_checks):
        label = f"checks[{index}]"
        if not isinstance(raw, dict):
            raise PlanError(f"{label} must be an object")
        identifier = raw.get("id")
        if not isinstance(identifier, str) or CHECK_ID.fullmatch(identifier) is None:
            raise PlanError(f"{label}.id must be a lower-case check id")
        if identifier in ids:
            raise PlanError(f"duplicate check id {identifier!r}")
        ids.add(identifier)
        argv = raw.get("argv")
        if (
            not isinstance(argv, list)
            or not argv
            or not all(isinstance(item, str) and item for item in argv)
        ):
            raise PlanError(f"{label}.argv must be a non-empty string array")
        cwd = raw.get("cwd", ".")
        if not isinstance(cwd, str) or not cwd:
            raise PlanError(f"{label}.cwd must be a non-empty relative path")
        timeout = raw.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS)
        checks.append(
            CheckSpec(
                id=identifier,
                argv=tuple(argv),
                cwd=cwd,
                timeout_seconds=_positive_number(timeout, f"{label}.timeout_seconds"),
            )
        )
    return scope, tuple(checks)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _worked_out_cwd(root: Path, relative: str) -> Path:
    cwd = (root / relative).resolve()
    if not cwd.is_relative_to(root):
        raise PlanError("check cwd must stay inside the repository root")
    if not cwd.is_dir():
        raise PlanError(f"check cwd does not exist: {relative}")
    return cwd


def _ensure_safe_output(root: Path, output: Path, checks: tuple[CheckSpec, ...]) -> None:
    """Refuse output inside the repo unless Git ignores every generated path."""
    paths = [output]
    for spec in checks:
        paths.extend(
            [
                output.parent / f"{output.name}.{spec.id}.stdout.log",
                output.parent / f"{output.name}.{spec.id}.stderr.log",
            ]
        )
    for path in paths:
        if not path.resolve().is_relative_to(root):
            continue
        relative = path.resolve().relative_to(root).as_posix()
        ignored = run_git(root, "check-ignore", "--quiet", "--", relative)
        if ignored.returncode == 1:
            raise PlanError(
                "evidence output must be outside the repository or Git-ignored "
                "(add .local-evidence/ to .gitignore)"
            )
        if ignored.returncode != 0:
            raise PlanError("cannot determine whether the evidence output path is ignored")


def _evidence_item(path: Path, root: Path, role: str) -> dict[str, object]:
    data = path.read_bytes()
    try:
        display = path.resolve().relative_to(root).as_posix()
    except ValueError:
        display = str(path.resolve())
    return {"path": display, "sha256": _sha(data), "bytes": len(data), "role": role}


def run_plan(
    root: Path,
    plan_path: Path,
    output: Path,
    *,
    stage: str = "04",
    scope: str | None = None,
    observed_at: datetime | None = None,
) -> dict[str, object]:
    """Execute plan commands in order and write one evidence packet.

    Output logs and the packet are written below output's parent.  The caller
    should normally choose an ignored directory such as .local-evidence/.
    """
    root = root.resolve()
    output = output.resolve()
    plan_scope, checks = load_plan(plan_path)
    cwds = [_worked_out_cwd(root, spec.cwd) for spec in checks]
    _ensure_safe_output(root, output, checks)
    output.parent.mkdir(parents=True, exist_ok=True)
    effective_scope = scope or plan_scope or f"quality evidence for {root.name}"
    before = source_state(root)
    started_at = datetime.now(UTC)

    packet_checks: dict[str, dict[str, object]] = {}
    blockers: list[dict[str, object]] = []
    evidence: list[dict[str, object]] = []

    for spec, cwd in zip(checks, cwds, strict=True):
        stdout_path = output.parent / f"{output.name}.{spec.id}.stdout.log"
        stderr_path = output.parent / f"{output.name}.{spec.id}.stderr.log"
        check_started = datetime.now(UTC)
        timed_out = False
        launch_error: str | None = None
        try:
            process = subprocess.run(
                list(spec.argv),
                cwd=cwd,
                capture_output=True,
                check=False,
                timeout=spec.timeout_seconds,
            )
            exit_code = process.returncode
            stdout = process.stdout
            stderr = process.stderr
        except subprocess.TimeoutExpired as error:
            timed_out = True
            exit_code = None
            stdout = error.stdout or b""
            stderr = error.stderr or b""
        except OSError as error:
            launch_error = str(error)
            exit_code = None
            stdout = b""
            stderr = str(error).encode("utf-8", errors="replace")

        check_ended = datetime.now(UTC)
        stdout_path.write_bytes(stdout)
        stderr_path.write_bytes(stderr)
        evidence.extend(
            [
                _evidence_item(stdout_path, root, f"{spec.id}.stdout"),
                _evidence_item(stderr_path, root, f"{spec.id}.stderr"),
            ]
        )

        if launch_error is not None:
            state, reason = "blocked", f"command could not start: {launch_error}"
            blockers.append(
                blocker("COMMAND_START_FAILED", f"check {spec.id} could not start", check=spec.id)
            )
        elif timed_out:
            state, reason = "blocked", f"timed out after {spec.timeout_seconds:g}s"
            blockers.append(blocker("COMMAND_TIMEOUT", f"check {spec.id} timed out", check=spec.id))
        elif exit_code == 0:
            state, reason = "passed", "exit code 0"
        else:
            state, reason = "failed", f"exit code {exit_code}"
            blockers.append(
                blocker(
                    "COMMAND_FAILED",
                    f"check {spec.id} exited with code {exit_code}",
                    check=spec.id,
                )
            )

        packet_checks[spec.id] = {
            "state": state,
            "reason": reason,
            "exit_code": exit_code,
            "cwd": spec.cwd,
            "argv": list(spec.argv),
            "started_at": timestamp(check_started),
            "ended_at": timestamp(check_ended),
            "duration_ms": round((check_ended - check_started).total_seconds() * 1000),
            "stdout": str(stdout_path),
            "stderr": str(stderr_path),
            "stdout_sha256": _sha(stdout),
            "stderr_sha256": _sha(stderr),
            "timed_out": timed_out,
        }

    after = source_state(root)
    warnings: list[dict[str, object]] = []
    if after["digest"] != before["digest"]:
        blockers.append(
            blocker(
                "SOURCE_CHANGED_DURING_RUN",
                "The Git source fingerprint changed while checks were running.",
            )
        )
        for item in packet_checks.values():
            if item["state"] == "passed":
                item["state"] = "stale"
                item["reason"] = "source changed during execution"

    packet = build_packet(
        tool=TOOL,
        stage=stage,
        scope=effective_scope,
        source_version=str(before["digest"]),
        checks=packet_checks,
        blockers=blockers,
        warnings=warnings,
        evidence=evidence,
        details={
            "root": str(root),
            "plan": str(plan_path.resolve()),
            "source_before": before,
            "source_after": after,
            "started_at": timestamp(started_at),
            "finished_at": timestamp(datetime.now(UTC)),
            "environment": {
                "platform": platform.platform(),
                "python": platform.python_version(),
            },
            "commands": [str(spec.argv) for spec in checks],
        },
        observed_at=observed_at,
    )
    write_packet(output, packet)
    return packet


def check_current(report: dict[str, object], root: Path) -> list[str]:
    """Return stale-related errors for a previously written evidence packet."""
    current = source_state(root)["digest"]
    if report.get("source_version") == current:
        return []
    return [f"source changed since report: {report.get('source_version')} != {current}"]


def parse_args(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stage", choices=("03", "04", "05", "06"), default="04")
    parser.add_argument("--scope")
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    args = parse_args(arguments)
    try:
        packet = run_plan(
            args.root,
            args.plan,
            args.output,
            stage=args.stage,
            scope=args.scope,
            observed_at=datetime.now(UTC),
        )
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
