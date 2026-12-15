"""Collect read-only PR readiness facts for the current GitHub head.

The collector reads a PR and its check-runs through the authenticated gh CLI,
compares them with the current checkout and optional local evidence packets,
and emits the shared evidence contract.  It never reviews semantically,
verifies App identity, writes GitHub state, approves or merges.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from scripts.evidence_contract import ContractError, blocker, build_packet, read_packet
from scripts.source_state import source_state

TOOL = "pr-readiness"
Api = Callable[[str], object]


class ReadinessError(ValueError):
    """The GitHub response or invocation shape cannot be used safely."""


def _short(value: object, limit: int = 24) -> str:
    return str(value)[:limit]


def _check_state(run: dict[str, object]) -> tuple[str, str]:
    status = run.get("status")
    conclusion = run.get("conclusion")
    if status != "completed":
        return "not-run", f"check status is {status!r}"
    if conclusion == "success":
        return "passed", "check completed successfully"
    return "failed", f"check conclusion is {conclusion!r}"


def _normalise_runs(payload: object) -> list[dict[str, object]]:
    if isinstance(payload, list):
        return [run for run in payload if isinstance(run, dict)]
    if isinstance(payload, dict) and isinstance(payload.get("check_runs"), list):
        return [run for run in payload["check_runs"] if isinstance(run, dict)]
    raise ReadinessError("check-runs response is malformed")


def evaluate_pr(
    *,
    root: Path,
    repository: str,
    number: int,
    required_checks: list[str],
    api: Api,
    evidence_paths: list[Path] | None = None,
    observed_at: datetime | None = None,
) -> dict[str, object]:
    """Read a PR from GitHub-shaped data and emit one evidence packet."""
    if not required_checks or any(not name.strip() for name in required_checks):
        raise ReadinessError("at least one non-empty required check is required")
    number = number
    if number <= 0:
        raise ReadinessError("PR number must be positive")
    state = source_state(root)
    pr = api(f"repos/{repository}/pulls/{number}")
    if not isinstance(pr, dict):
        raise ReadinessError("PR response is malformed")
    head_data = pr.get("head")
    base_data = pr.get("base")
    if not isinstance(head_data, dict) or not isinstance(base_data, dict):
        raise ReadinessError("PR head/base are missing")
    head = head_data.get("sha")
    base = base_data.get("sha")
    if not isinstance(head, str) or not isinstance(base, str):
        raise ReadinessError("PR head/base sha are missing")

    checks: dict[str, dict[str, object]] = {}
    blockers: list[dict[str, object]] = []
    checks["github.checkout.head"] = {
        "state": "passed" if state["commit"] == head else "stale",
        "reason": f"checkout {state['commit']} vs PR head {head}",
    }
    if state["commit"] != head:
        blockers.append(
            blocker(
                "CHECKOUT_NOT_AT_PR_HEAD",
                f"checkout {state['commit']} is not PR head {head}",
                check="github.checkout.head",
            )
        )
    checks["github.checkout.clean"] = {
        "state": "passed" if not state["dirty"] else "failed",
        "reason": "working tree has uncommitted content" if state["dirty"] else "clean checkout",
    }
    if state["dirty"]:
        blockers.append(
            blocker(
                "CHECKOUT_DIRTY",
                "the checkout has uncommitted content",
                check="github.checkout.clean",
            )
        )

    open_state = pr.get("state") == "open" and not pr.get("merged", False)
    checks["github.pr.open"] = {
        "state": "passed" if open_state else "failed",
        "reason": f"PR state is {pr.get('state')!r}",
    }
    if not open_state:
        blockers.append(
            blocker("PR_NOT_OPEN", "the pull request is not open", check="github.pr.open")
        )
    draft = bool(pr.get("draft"))
    checks["github.pr.ready"] = {
        "state": "failed" if draft else "passed",
        "reason": "PR is still a draft" if draft else "PR is not a draft",
    }
    if draft:
        blockers.append(
            blocker("PR_IS_DRAFT", "the pull request is still a draft", check="github.pr.ready")
        )

    runs = _normalise_runs(api(f"repos/{repository}/commits/{head}/check-runs?per_page=100"))
    for name in required_checks:
        matching = [run for run in runs if run.get("name") == name]
        check_key = f"github.check.{name}"
        if not matching:
            checks[check_key] = {"state": "not-run", "reason": "no check-run with this name"}
            blockers.append(
                blocker(
                    "REQUIRED_CHECK_MISSING",
                    f"required check {name} has no check-run",
                    check=check_key,
                )
            )
            continue
        latest = max(matching, key=lambda item: item.get("id", 0))
        run_state, reason = _check_state(latest)
        if latest.get("head_sha") != head:
            run_state, reason = "stale", f"check-run is for head {latest.get('head_sha')}"
            blockers.append(
                blocker(
                    "REQUIRED_CHECK_STALE",
                    f"required check {name} is not on PR head",
                    check=check_key,
                )
            )
        elif run_state != "passed":
            blockers.append(
                blocker(
                    "REQUIRED_CHECK_NOT_SUCCESS",
                    f"required check {name}: {reason}",
                    check=check_key,
                )
            )
        checks[check_key] = {
            "state": run_state,
            "reason": reason,
            "id": latest.get("id"),
            "head_sha": latest.get("head_sha"),
            "conclusion": latest.get("conclusion"),
            "url": latest.get("html_url"),
        }

    evidence_details: list[dict[str, object]] = []
    for index, path in enumerate(evidence_paths or [], start=1):
        key = f"evidence.{index}"
        try:
            packet = read_packet(path)
            same = packet.get("source_version") == state["digest"]
            checks[key] = {
                "state": "passed" if same else "stale",
                "reason": (
                    f"evidence source {packet.get('source_version')} vs current {state['digest']}"
                ),
            }
            evidence_details.append(
                {"path": str(path), "tool": packet.get("tool"), "state": checks[key]["state"]}
            )
            if not same:
                blockers.append(
                    blocker(
                        "EVIDENCE_SOURCE_MISMATCH",
                        f"evidence packet {path} does not match the current source digest",
                        check=key,
                    )
                )
        except (OSError, ValueError, json.JSONDecodeError) as error:
            checks[key] = {"state": "blocked", "reason": str(error)}
            evidence_details.append({"path": str(path), "state": "blocked", "error": str(error)})
            blockers.append(
                blocker("EVIDENCE_INVALID", f"evidence packet {path} is invalid", check=key)
            )

    return build_packet(
        tool=TOOL,
        stage="05",
        scope=f"{repository}#{number} @ {_short(head, 12)}",
        source_version=str(state["digest"]),
        checks=checks,
        blockers=blockers,
        details={
            "repository": repository,
            "pull_request": number,
            "head_sha": head,
            "base_sha": base,
            "draft": draft,
            "mergeable": pr.get("mergeable"),
            "mergeable_state": pr.get("mergeable_state"),
            "checkout_commit": state["commit"],
            "evidence": evidence_details,
            "required_checks": required_checks,
            "authorization": "no merge or production authorization",
        },
        observed_at=observed_at,
    )


def _gh_api(endpoint: str) -> object:
    arguments = ["gh", "api", endpoint]
    if "check-runs" in endpoint:
        arguments += ["--paginate", "--slurp"]
    result = subprocess.run(arguments, capture_output=True, text=True, check=False, timeout=120)
    if result.returncode != 0:
        raise ReadinessError(result.stderr.strip() or "gh api failed")
    value = json.loads(result.stdout)
    if "check-runs" in endpoint:
        pages = value if isinstance(value, list) else [value]
        return [
            run for page in pages if isinstance(page, dict) for run in page.get("check_runs", [])
        ]
    if isinstance(value, list) and len(value) == 1:
        return value[0]
    return value


def parse_args(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--repository", required=True)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--required-check", action="append", required=True)
    parser.add_argument("--evidence", type=Path, action="append", default=[])
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    args = parse_args(arguments)
    try:
        packet = evaluate_pr(
            root=args.root,
            repository=args.repository,
            number=args.pr,
            required_checks=args.required_check,
            api=_gh_api,
            evidence_paths=args.evidence,
            observed_at=datetime.now(UTC),
        )
    except (ReadinessError, ContractError, subprocess.SubprocessError) as error:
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
