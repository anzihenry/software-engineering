"""Read-only Git branch preflight for a task about to change files.

Exit 0 means this tool found no blocker; it does not grant permission to write,
merge, clean or discard anything.  Blockers are UPPER_SNAKE codes in the shared
evidence packet contract.  Dirty worktrees and missing upstreams are warnings
unless --require-clean turns dirtiness into a blocker.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from scripts.evidence_contract import ContractError, blocker, build_packet
from scripts.source_state import run_git, source_state

TOOL = "branch-preflight"
DEFAULT_STAGE = "04"


def _text(process: Any) -> str:
    return process.stdout.decode("utf-8", errors="replace").strip()


def _lines(process: Any) -> list[str]:
    return [line for line in _text(process).splitlines() if line.strip()]


def _worktrees(root: Path) -> tuple[list[dict[str, object]], bool]:
    process = run_git(root, "worktree", "list", "--porcelain")
    if process.returncode != 0:
        return [], False
    result: list[dict[str, object]] = []
    current: dict[str, object] = {}
    for line in _text(process).splitlines() + [""]:
        if not line.strip():
            if current:
                result.append(current)
                current = {}
            continue
        key, _, value = line.partition(" ")
        if key == "worktree":
            current["path"] = value
        elif key == "HEAD":
            current["head"] = value
        elif key == "branch":
            current["branch"] = value.removeprefix("refs/heads/")
        elif key == "detached":
            current["detached"] = True
        elif key == "bare":
            current["bare"] = True
    return result, True


def _default_branch(root: Path, explicit: str | None) -> str | None:
    if explicit:
        return explicit
    symbolic = run_git(root, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if symbolic.returncode == 0 and _text(symbolic):
        value = _text(symbolic)
        return value.removeprefix("origin/")
    return None


def _operations_in_progress(root: Path) -> tuple[list[str], bool]:
    git_dir = run_git(root, "rev-parse", "--absolute-git-dir")
    if git_dir.returncode != 0:
        return [], False
    directory = Path(_text(git_dir))
    names = ["MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG"]
    operations = [name for name in names if (directory / name).exists()]
    if (directory / "rebase-merge").exists() or (directory / "rebase-apply").exists():
        operations.append("REBASE_IN_PROGRESS")
    return sorted(operations), True


def collect(
    root: Path,
    *,
    default_branch: str | None = None,
    require_clean: bool = False,
    stage: str = DEFAULT_STAGE,
    scope: str | None = None,
    observed_at: datetime | None = None,
) -> dict[str, object]:
    """Collect facts and blocker codes for the current branch/worktree."""
    root = root.resolve()
    top = run_git(root, "rev-parse", "--show-toplevel")
    if top.returncode != 0:
        raise ValueError("NOT_A_GIT_REPOSITORY")
    repo = Path(_text(top)).resolve()

    state = source_state(repo)
    branch_process = run_git(repo, "symbolic-ref", "--quiet", "--short", "HEAD")
    branch = _text(branch_process) if branch_process.returncode == 0 else None
    default = _default_branch(repo, default_branch)
    worktrees, worktrees_readable = _worktrees(repo)
    operations, operations_readable = _operations_in_progress(repo)

    upstream_process = run_git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    upstream = _text(upstream_process) if upstream_process.returncode == 0 else None
    ahead: int | None = None
    behind: int | None = None
    if upstream:
        counts = run_git(repo, "rev-list", "--left-right", "--count", "HEAD...@{u}")
        if counts.returncode == 0:
            parts = _text(counts).split()
            if len(parts) == 2:
                ahead, behind = int(parts[0]), int(parts[1])

    status_process = run_git(repo, "status", "--porcelain=v1", "--untracked-files=all")
    status_readable = status_process.returncode == 0
    dirty_paths = _lines(status_process) if status_readable else []
    dirty = bool(dirty_paths)

    blockers: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    checks: dict[str, dict[str, object]] = {}

    checks["git.repository"] = {"state": "passed"}
    if not status_readable:
        checks["git.status"] = {"state": "blocked", "reason": "git status failed"}
        blockers.append(
            blocker(
                "GIT_STATUS_UNAVAILABLE",
                "The worktree status could not be read.",
                check="git.status",
            )
        )
    if not operations_readable:
        checks["git.operation"] = {"state": "blocked", "reason": "cannot read Git operation state"}
        blockers.append(
            blocker(
                "GIT_OPERATION_STATE_UNKNOWN",
                "The Git operation state could not be read.",
                check="git.operation",
            )
        )
    elif operations:
        checks["git.operation"] = {
            "state": "failed",
            "reason": "operation in progress: " + ", ".join(operations),
        }
        blockers.append(
            blocker(
                "GIT_OPERATION_IN_PROGRESS",
                "A merge/rebase/cherry-pick/revert/bisect operation is in progress.",
                check="git.operation",
            )
        )
    else:
        checks["git.operation"] = {"state": "passed"}

    if branch:
        checks["head.attached"] = {"state": "passed"}
    else:
        checks["head.attached"] = {"state": "failed", "reason": "HEAD is detached"}
        blockers.append(
            blocker(
                "HEAD_DETACHED",
                "HEAD is detached; start a task branch before editing.",
                check="head.attached",
            )
        )

    if default is None:
        checks["branch.not-default"] = {
            "state": "blocked",
            "reason": "cannot determine the default branch; pass --default-branch",
        }
        blockers.append(
            blocker(
                "DEFAULT_BRANCH_UNKNOWN",
                "The default branch is unknown; pass --default-branch or configure origin/HEAD.",
                check="branch.not-default",
            )
        )
    elif branch is None:
        checks["branch.not-default"] = {
            "state": "not-applicable",
            "reason": "HEAD is detached; there is no current branch",
            "basis": "default-branch comparison requires an attached branch",
        }
    elif branch == default:
        checks["branch.not-default"] = {
            "state": "failed",
            "reason": f"current branch {branch!r} is the default branch",
        }
        blockers.append(
            blocker(
                "ON_DEFAULT_BRANCH",
                f"Current branch {branch!r} is the default branch; create or reuse a task branch.",
                check="branch.not-default",
            )
        )
    else:
        checks["branch.not-default"] = {"state": "passed"}

    if not worktrees_readable:
        checks["branch.worktree-isolation"] = {
            "state": "blocked",
            "reason": "git worktree list failed",
        }
        blockers.append(
            blocker(
                "GIT_WORKTREE_LIST_FAILED",
                "The worktree list could not be read.",
                check="branch.worktree-isolation",
            )
        )
    elif branch is None:
        checks["branch.worktree-isolation"] = {"state": "passed"}
    else:
        same_branch_worktrees = [item for item in worktrees if item.get("branch") == branch]
        checks["branch.worktree-isolation"] = (
            {"state": "passed"}
            if len(same_branch_worktrees) <= 1
            else {"state": "failed", "reason": "branch is checked out in multiple worktrees"}
        )
        if len(same_branch_worktrees) > 1:
            blockers.append(
                blocker(
                    "BRANCH_IN_MULTIPLE_WORKTREES",
                    f"Branch {branch!r} is checked out in multiple worktrees.",
                    check="branch.worktree-isolation",
                )
            )

    if not status_readable:
        checks["worktree.clean"] = {"state": "blocked", "reason": "git status failed"}
    else:
        checks["worktree.clean"] = (
            {"state": "passed"}
            if not dirty
            else {
                "state": "failed" if require_clean else "not-applicable",
                "reason": "worktree has uncommitted changes"
                if require_clean
                else "worktree has uncommitted changes; confirm they belong to this task",
                **(
                    {"basis": "preflight without --require-clean does not require a clean tree"}
                    if not require_clean
                    else {}
                ),
            }
        )
    if status_readable and dirty:
        if require_clean:
            blockers.append(
                blocker(
                    "WORKTREE_DIRTY",
                    "Worktree has uncommitted changes and --require-clean was requested.",
                    check="worktree.clean",
                )
            )
        else:
            warnings.append(
                blocker(
                    "WORKTREE_DIRTY",
                    "Uncommitted changes exist; confirm ownership before staging or committing.",
                    check="worktree.clean",
                )
            )

    if upstream is None:
        warnings.append(blocker("NO_UPSTREAM", "The current branch has no configured upstream."))
    elif behind:
        warnings.append(
            blocker(
                "UPSTREAM_BEHIND",
                f"The branch is missing {behind} upstream commit(s); synchronize before verifying.",
            )
        )

    if scope is None:
        scope = f"branch:{branch or 'detached'}@{str(state['commit'])[:12]}"
    details: dict[str, object] = {
        "head": state["commit"],
        "branch": branch,
        "default_branch": default,
        "dirty": dirty,
        "dirty_paths": dirty_paths[:100],
        "dirty_paths_truncated": len(dirty_paths) > 100,
        "operations_in_progress": operations,
        "worktrees": [
            {
                "path": str(item.get("path", "")),
                "branch": item.get("branch"),
                "current": Path(str(item.get("path", ""))).resolve() == repo,
            }
            for item in worktrees
        ],
        "upstream": upstream,
        "ahead": ahead,
        "behind": behind,
        "worktree_digest": state["digest"],
    }
    source_version = str(state["digest"])
    return build_packet(
        tool=TOOL,
        stage=stage,
        scope=scope,
        source_version=source_version,
        checks=checks,
        blockers=blockers,
        warnings=warnings,
        details=details,
        observed_at=observed_at,
    )


def parse_args(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--default-branch")
    parser.add_argument("--require-clean", action="store_true")
    parser.add_argument("--stage", choices=("03", "04", "05", "06"), default=DEFAULT_STAGE)
    parser.add_argument("--scope")
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    args = parse_args(arguments)
    try:
        packet = collect(
            args.root,
            default_branch=args.default_branch,
            require_clean=args.require_clean,
            stage=args.stage,
            scope=args.scope,
            observed_at=datetime.now(UTC),
        )
    except ContractError as error:
        print(
            json.dumps(
                {"tool": TOOL, "status": "blocked", "error": str(error)},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 2
    except ValueError as error:
        if str(error) == "NOT_A_GIT_REPOSITORY":
            print(
                json.dumps(
                    {
                        "tool": TOOL,
                        "status": "blocked",
                        "blockers": [
                            {
                                "code": "NOT_A_GIT_REPOSITORY",
                                "message": "--root is not inside a Git work tree",
                            }
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 2
        raise
    print(json.dumps(packet, ensure_ascii=False, indent=2))
    return 1 if packet["status"] == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())
