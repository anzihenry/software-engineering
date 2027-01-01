"""Fingerprint the local source tree for evidence without changing Git state."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

from scripts.evidence_contract import ContractError


def run_git(root: Path, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    """Run one parameterized Git command without shell expansion."""
    return subprocess.run(
        ["git", "-C", str(root), *arguments],
        capture_output=True,
        check=False,
        timeout=30,
    )


def _text(process: subprocess.CompletedProcess[bytes]) -> str:
    return process.stdout.decode("utf-8", errors="replace").strip()


def _file_balance(root: Path, paths: list[bytes]) -> list[list[object]]:
    entries: list[list[object]] = []
    for raw_path in sorted(paths):
        relative = os.fsdecode(raw_path)
        target = root / relative
        try:
            if target.is_symlink():
                content = os.readlink(target).encode("utf-8", errors="surrogateescape")
                executable = False
            elif target.is_file():
                content = target.read_bytes()
                executable = bool(target.stat().st_mode & 0o111)
            else:
                continue
        except OSError as error:
            raise ContractError(f"unable to read untracked source file: {relative}") from error
        entries.append([relative, hashlib.sha256(content).hexdigest(), executable])
    return entries


def source_state(root: Path) -> dict[str, object]:
    """Return commit, dirty flag and content digest for the current source object.

    The digest covers HEAD, the full binary diff against HEAD and all untracked
    files not ignored by Git.  It changes when the working tree changes, so a
    check result can become stale even when HEAD did not move.
    """
    top = run_git(root, "rev-parse", "--show-toplevel")
    if top.returncode != 0:
        raise ContractError("not a Git work tree")
    repo = Path(_text(top)).resolve()

    head_process = run_git(repo, "rev-parse", "--verify", "HEAD")
    head = _text(head_process) if head_process.returncode == 0 else ""
    diff = b""
    if head:
        diff_process = run_git(
            repo, "diff", "--binary", "--no-ext-diff", "--no-textconv", head, "--"
        )
        if diff_process.returncode != 0:
            raise ContractError("unable to read Git diff for source identity")
        diff = diff_process.stdout

    untracked_process = run_git(repo, "ls-files", "--others", "--exclude-standard", "-z")
    if untracked_process.returncode != 0:
        raise ContractError("unable to list untracked files for source identity")
    untracked = [entry for entry in untracked_process.stdout.split(b"\0") if entry]
    payload = {
        "commit": head or None,
        "diff_sha256": hashlib.sha256(diff).hexdigest(),
        "untracked": _file_balance(repo, untracked),
    }
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {
        "commit": head or None,
        "dirty": bool(diff) or bool(untracked),
        "digest": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    }
