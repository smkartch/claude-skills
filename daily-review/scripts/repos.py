#!/usr/bin/env python3
"""Track the upstream commits to review across the git repositories on CDPATH.

`scan` fetches each repository and reports the commits on its default branch
since the last reviewed commit. `mark` records the commits from the latest
scan as reviewed. Repository discovery and the review.skip, review.omit, and
review.branch settings follow the gitreview tool.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, NamedTuple, Optional, Sequence

DEFAULT_STATE_DIRECTORY = "~/.local/state/daily-review"
FETCH_TIMEOUT_SECONDS = 120
FETCH_WORKERS = 8
COMMIT_LIST_LIMIT = 50


@dataclass
class GitResult:
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


def run_git(repository: Path, *arguments: str, timeout: float = 30) -> GitResult:
    environment = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        completed = subprocess.run(
            ["git", "-C", str(repository), *arguments],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            env=environment,
        )
    except subprocess.TimeoutExpired:
        return GitResult(124, "", f"git {arguments[0]} timed out after {timeout:.0f}s")
    return GitResult(completed.returncode, completed.stdout.strip(), completed.stderr.strip())


def scan_roots(cdpath: Optional[str]) -> list[Path]:
    roots = [Path(entry).expanduser() for entry in (cdpath or "").split(":") if entry not in ("", ".")]
    if not roots:
        raise ValueError("CDPATH has no repository roots; export it in ~/.zshenv")
    return roots


class Discovery(NamedTuple):
    repositories: list[Path]
    unreadable: list[Path]


def discover_repositories(roots: Iterable[Path]) -> Discovery:
    """Find the git repositories directly inside each root. The scan is not recursive."""
    seen = set()
    discovery = Discovery([], [])
    for root in roots:
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir()):
            try:
                resolved = child.resolve()
                is_repository = (child / ".git").exists()
            except PermissionError:
                discovery.unreadable.append(child)
                continue
            if is_repository and resolved not in seen:
                seen.add(resolved)
                discovery.repositories.append(child)
    return discovery


def config_flag(repository: Path, key: str) -> bool:
    result = run_git(repository, "config", "--type=bool", "--get", key)
    return result.ok and result.stdout == "true"


def default_branch(repository: Path) -> Optional[str]:
    configured = run_git(repository, "config", "--get", "review.branch")
    if configured.ok and configured.stdout:
        return configured.stdout
    origin_head = run_git(repository, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if origin_head.ok and origin_head.stdout.startswith("origin/"):
        return origin_head.stdout[len("origin/"):]
    for candidate in ("master", "main"):
        if run_git(repository, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{candidate}").ok:
            return candidate
    return None


def fetch(repository: Path) -> Optional[str]:
    """Fetch from the default remotes. Return an error message, or None on success."""
    result = run_git(repository, "fetch", "--quiet", timeout=FETCH_TIMEOUT_SECONDS)
    if result.ok:
        return None
    # ssh prints "** WARNING" lines about key exchange on each connection; they hide the real error.
    lines = [line for line in result.stderr.splitlines() if line.strip() and not line.startswith("**")]
    return lines[-1] if lines else f"git fetch exited with status {result.returncode}"


def list_commits(repository: Path, revision_range: str) -> list[dict]:
    log = run_git(
        repository, "log", "--format=%h%x09%an%x09%ad%x09%s", "--date=short",
        f"--max-count={COMMIT_LIST_LIMIT}", revision_range,
    )
    commits = []
    for line in log.stdout.splitlines():
        sha, author, date, subject = (line.split("\t", 3) + ["", "", ""])[:4]
        commits.append({"sha": sha, "author": author, "date": date, "subject": subject})
    return commits


def review_status(repository: Path, marker: Optional[dict], should_fetch: bool) -> dict:
    entry: dict = {"repository": repository.name, "path": str(repository)}
    if config_flag(repository, "review.omit"):
        entry["omitted"] = True
    if should_fetch:
        error = fetch(repository)
        if error:
            return {**entry, "status": "fetch-error", "error": error}
    branch = default_branch(repository)
    upstream = run_git(repository, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{branch}") if branch else None
    if upstream is None or not upstream.ok:
        return {**entry, "status": "no-default-branch", "branch": branch}
    head = upstream.stdout
    entry.update(branch=branch, sha=head)
    if marker is None or marker.get("branch") != branch:
        return {**entry, "status": "baseline"}
    reviewed = marker["sha"]
    if reviewed == head:
        return {**entry, "status": "current"}
    if not run_git(repository, "merge-base", "--is-ancestor", reviewed, head).ok:
        return {**entry, "status": "rewritten", "reviewed_sha": reviewed, "recent_commits": list_commits(repository, head)[:10]}
    revision_range = f"{reviewed}..{head}"
    commit_count = int(run_git(repository, "rev-list", "--count", revision_range).stdout or 0)
    return {
        **entry,
        "status": "new-commits",
        "reviewed_sha": reviewed,
        "commit_count": commit_count,
        "shortstat": run_git(repository, "diff", "--shortstat", reviewed, head).stdout,
        "commits": list_commits(repository, revision_range),
        "commits_truncated": commit_count > COMMIT_LIST_LIMIT,
    }


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=1, sort_keys=True))
    os.replace(temporary, path)


def scan(repositories: Sequence[Path], state_directory: Path, now: datetime.datetime, should_fetch: bool) -> dict:
    markers_path = state_directory / "markers.json"
    markers = load_json(markers_path, {})
    candidates = [repository for repository in repositories if not config_flag(repository, "review.skip")]
    with concurrent.futures.ThreadPoolExecutor(FETCH_WORKERS) as pool:
        entries = list(pool.map(
            lambda repository: review_status(repository, markers.get(str(repository)), should_fetch),
            candidates,
        ))

    snapshot = {}
    for entry in entries:
        if "sha" not in entry:
            continue
        snapshot[entry["path"]] = {"branch": entry["branch"], "sha": entry["sha"]}
        if entry["status"] == "baseline":
            markers[entry["path"]] = {"branch": entry["branch"], "sha": entry["sha"], "reviewed": now.date().isoformat()}
    save_json(markers_path, markers)
    save_json(state_directory / "snapshot.json", {"scanned": now.isoformat(timespec="seconds"), "repositories": snapshot})

    counts: dict = {}
    for entry in entries:
        counts[entry["status"]] = counts.get(entry["status"], 0) + 1
    return {
        "scanned": now.isoformat(timespec="seconds"),
        "fetched": should_fetch,
        "skipped": len(repositories) - len(candidates),
        "counts": counts,
        "baseline": [entry["repository"] for entry in entries if entry["status"] == "baseline"],
        "repositories": [entry for entry in entries if entry["status"] not in ("current", "baseline")],
    }


def resolve_selection(selection: Sequence[str], paths: Iterable[str]) -> list[str]:
    paths = list(paths)
    chosen, problems = [], []
    for name in selection:
        matches = [path for path in paths if path == name or Path(path).name == name]
        if len(matches) == 1:
            chosen.append(matches[0])
        elif not matches:
            problems.append(f"{name}: not in the latest scan")
        else:
            problems.append(f"{name}: ambiguous, use one of {', '.join(matches)}")
    if problems:
        raise ValueError("; ".join(problems))
    return chosen


def mark(selection: Sequence[str], mark_all: bool, state_directory: Path, today: datetime.date) -> list[str]:
    snapshot = load_json(state_directory / "snapshot.json", None)
    if snapshot is None:
        raise ValueError("no scan to mark; run `scan` first")
    scanned = snapshot["repositories"]
    chosen = list(scanned) if mark_all else resolve_selection(selection, scanned)
    markers_path = state_directory / "markers.json"
    markers = load_json(markers_path, {})
    for path in chosen:
        markers[path] = {**scanned[path], "reviewed": today.isoformat()}
    save_json(markers_path, markers)
    return [Path(path).name for path in chosen]


def main(arguments: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-directory", default=DEFAULT_STATE_DIRECTORY)
    commands = parser.add_subparsers(dest="command", required=True)
    scan_parser = commands.add_parser("scan", help="fetch, then report new commits since the last review")
    scan_parser.add_argument("--no-fetch", action="store_true", help="use the refs that are already fetched")
    mark_parser = commands.add_parser("mark", help="record the commits from the latest scan as reviewed")
    mark_parser.add_argument("repositories", nargs="*", help="repository names or paths")
    mark_parser.add_argument("--all", action="store_true", dest="mark_all")
    options = parser.parse_args(arguments)
    state_directory = Path(options.state_directory).expanduser()

    if options.command == "scan":
        try:
            roots = scan_roots(os.environ.get("CDPATH"))
        except ValueError as error:
            print(f"error: {error}", file=sys.stderr)
            return 1
        discovery = discover_repositories(roots)
        report = scan(discovery.repositories, state_directory, datetime.datetime.now(), not options.no_fetch)
        report["unreadable"] = [str(path) for path in discovery.unreadable]
        print(json.dumps(report, indent=1))
        return 0

    if not options.mark_all and not options.repositories:
        parser.error("mark needs repository names or --all")
    try:
        marked = mark(options.repositories, options.mark_all, state_directory, datetime.date.today())
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(json.dumps({"marked": marked}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
