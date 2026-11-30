#!/usr/bin/env python3
"""Collect git and pull request evidence for ClickUp task IDs.

Read-only, except an optional `git fetch --prune origin` in each repository.
Runs on the system Python 3.9.

Usage:
  evidence.py --root ~/code --ids 86abc1234,86def5678 \
      [--hint 86abc1234=jane/app-skeleton] [--fetch] [--since-days 30]

Output: JSON on stdout.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

GH = shutil.which("gh")


def run(cmd, timeout=60):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def git(repo, *args, timeout=60):
    return run(["git", "-C", repo, *args], timeout=timeout)


def find_repos(roots):
    repos = []
    for root in roots:
        root = os.path.expanduser(root)
        if not os.path.isdir(root):
            continue
        for name in sorted(os.listdir(root)):
            path = os.path.join(root, name)
            # A worktree has a .git file; it shares refs with its main repo, so skip it.
            if os.path.isdir(os.path.join(path, ".git")):
                repos.append(path)
    return repos


def origin_info(repo):
    rc, url, _ = git(repo, "remote", "get-url", "origin")
    if rc != 0:
        return None, None
    m = re.search(r"(github\.com|bitbucket\.org)[:/]+([^/]+/[^/]+?)(?:\.git)?/?$", url)
    if m:
        return m.group(1), m.group(2)
    return "other", None


def default_branch(repo):
    rc, out, _ = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if rc == 0 and "/" in out:
        return out.split("/", 1)[1]
    for b in ("main", "master"):
        if git(repo, "rev-parse", "--verify", "-q", "refs/remotes/origin/" + b)[0] == 0:
            return b
    return None


def gh_prs(slug, args):
    if not GH or not slug:
        return []
    fields = "number,title,state,isDraft,url,headRefName,mergedAt,createdAt"
    rc, out, _ = run([GH, "pr", "list", "-R", slug, "--state", "all", "--limit", "20",
                      "--json", fields, *args], timeout=60)
    if rc != 0 or not out:
        return []
    try:
        return json.loads(out)
    except ValueError:
        return []


def scan_repo(repo, ids, hints, fetch, since_days):
    result = {"repo": repo, "tasks": {}, "error": None}
    if fetch:
        rc, _, err = git(repo, "fetch", "--prune", "--quiet", "origin", timeout=90)
        if rc != 0:
            result["error"] = "fetch failed: " + (err.splitlines()[-1] if err else str(rc))
    host, slug = origin_info(repo)
    default = default_branch(repo)
    result.update(host=host, slug=slug, default=default)
    if not default:
        return result
    base = "origin/" + default

    rc, refs_out, _ = git(repo, "for-each-ref",
                          "--format=%(refname)\t%(objectname)\t%(committerdate:iso-strict)",
                          "refs/heads", "refs/remotes/origin")
    refs = {}
    for line in refs_out.splitlines():
        full, sha, date = (line.split("\t") + ["", ""])[:3]
        if full.startswith("refs/heads/"):
            short, kind = full[len("refs/heads/"):], "local"
        else:
            short, kind = full[len("refs/remotes/origin/"):], "remote"
        if short in ("HEAD", default):
            continue
        refs.setdefault(short, {})[kind] = {"sha": sha, "date": date}

    since = "--since=%d.days" % since_days
    rc, log_out, _ = git(repo, "log", "--all", since, "--format=%H\t%cI\t%an\t%s")
    commits = [l.split("\t", 3) for l in log_out.splitlines() if l.count("\t") >= 3]
    rc, base_out, _ = git(repo, "log", base, since, "--format=%H\t%cI\t%s")
    base_commits = [l.split("\t", 2) for l in base_out.splitlines() if l.count("\t") >= 2]

    for tid in ids:
        low = tid.lower()
        hint = hints.get(tid)
        names = [n for n in refs if low in n.lower() or n == hint]
        task_commits = [c for c in commits if low in c[3].lower()]
        if not names and not task_commits:
            continue
        branches = []
        for n in names:
            info = refs[n]
            tip = (info.get("local") or info.get("remote"))["sha"]
            ahead = git(repo, "rev-list", "--count", base + ".." + tip)[1]
            branches.append({
                "name": n,
                "local": "local" in info,
                "pushed": "remote" in info,
                "ahead_of_default": int(ahead) if ahead.isdigit() else None,
                "last_commit": (info.get("local") or info.get("remote"))["date"],
            })
        # A merge into the default branch: a commit on the default branch whose
        # subject names the task ID or one of the matched branch names.
        keys = [low] + [n.lower() for n in names]
        merges = [{"sha": c[0], "date": c[1], "subject": c[2]}
                  for c in base_commits if any(k in c[2].lower() for k in keys)]
        tags = []
        for m in merges[:3]:
            rc, t, _ = git(repo, "tag", "--contains", m["sha"])
            tags.extend(x for x in t.splitlines()[:20] if x not in tags)
        prs = []
        if host == "github.com":
            seen = set()
            searches = [["--search", tid + " in:title,body"]] + [["--head", n] for n in names]
            for args in searches:
                for pr in gh_prs(slug, args):
                    if pr["number"] not in seen:
                        seen.add(pr["number"])
                        prs.append(pr)
        result["tasks"][tid] = {
            "branches": branches,
            "commits": [{"sha": c[0][:10], "date": c[1], "author": c[2], "subject": c[3]}
                        for c in task_commits[:8]],
            "merges_into_default": merges[:5],
            "release_tags_containing_merge": tags,
            "prs": prs,
            "pr_lookup": "github" if host == "github.com" else "not available for " + str(host),
        }
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", action="append", required=True)
    ap.add_argument("--ids", required=True, help="comma-separated ClickUp task IDs")
    ap.add_argument("--hint", action="append", default=[], help="taskId=branch")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--since-days", type=int, default=30)
    a = ap.parse_args()

    ids = [i.strip() for i in a.ids.split(",") if i.strip()]
    hints = dict(h.split("=", 1) for h in a.hint if "=" in h)
    repos = find_repos(a.root)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda r: scan_repo(r, ids, hints, a.fetch, a.since_days), repos))

    out = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "repos_scanned": len(repos),
        "repo_errors": [{"repo": r["repo"], "error": r["error"]} for r in results if r["error"]],
        "tasks": {tid: [] for tid in ids},
    }
    for r in results:
        for tid, ev in r["tasks"].items():
            ev.update(repo=r["repo"], host=r["host"], slug=r["slug"], default=r["default"])
            out["tasks"][tid].append(ev)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
