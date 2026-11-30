#!/usr/bin/env bash
# Run make, then open the Bitbucket page that creates a pull request for the
# current branch, and suggest reviewers picked at random.
#
# Usage:
#   bbpr.sh             Run make, print the link and the reviewers, open the link.
#   bbpr.sh --no-open   Run make, print the link and the reviewers only.
#
# Run it inside a git repository whose origin remote is on bitbucket.org.
#
# Exit codes:
#   0  Success.
#   1  The repository or the branch is not ready for a pull request.
#   2  Unknown argument.
#   3  Origin does not have the branch. The script does not push.
#   4  make failed.
#   5  make passed, but it changed files in the working tree.

set -euo pipefail

REVIEWERS=(Scott Jerry Jared Ben Kiersten Mike Xan Jenny)
readonly REVIEWERS
readonly PICK=3
readonly LOG_LINES=50 # Lines of make output to show when make fails.

fail() {
    code="$1"
    shift
    echo "bbpr.sh: $*" >&2
    exit "$code"
}

open_link=1
case "${1:-}" in
    '') ;;
    --no-open) open_link=0 ;;
    *) fail 2 "unknown argument '$1'. The only option is --no-open." ;;
esac

top=$(git rev-parse --show-toplevel 2> /dev/null) ||
    fail 1 "the current directory is not inside a git repository."

branch=$(git symbolic-ref --quiet --short HEAD) ||
    fail 1 "HEAD is detached. Check out a branch first."

# Read the remote as written in the config. 'git remote get-url' applies
# insteadOf rewrites, which can hide the bitbucket.org host.
remote=$(git config --get remote.origin.url) ||
    fail 1 "the repository has no origin remote."

# Accept the SSH and HTTPS forms, on bitbucket.org or ssh.bitbucket.org:
#   git@bitbucket.org:workspace/repo.git
#   git@ssh.bitbucket.org:workspace/repo.git
#   ssh://git@bitbucket.org/workspace/repo.git
#   https://user@bitbucket.org/workspace/repo.git
repo_path=$(printf '%s\n' "$remote" |
    sed -E -n 's#^(git@|ssh://git@|https://([^@/]+@)?)(ssh\.)?bitbucket\.org[:/]([^/]+/[^/]+)$#\4#p')
repo_path="${repo_path%.git}"
[ -n "$repo_path" ] ||
    fail 1 "origin is not a bitbucket.org repository: $remote"

# A pull request from the default branch into itself makes no sense.
default_branch=$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2> /dev/null || true)
default_branch="${default_branch#origin/}"
case "$branch" in
    "$default_branch" | master | main)
        fail 1 "you are on '$branch'. Check out the branch you want reviewed." ;;
esac

# Run make from the top of the repository, the same as CI. Keep the output in a
# log and show only its tail on failure, because a full test run is long.
if [ -f "$top/GNUmakefile" ] || [ -f "$top/makefile" ] || [ -f "$top/Makefile" ]; then
    before=$(git status --porcelain)
    if [ -n "$before" ]; then
        echo "bbpr.sh: warning: the working tree has uncommitted changes. make runs on them, but the pull request does not include them." >&2
    fi

    tmp="${TMPDIR:-/tmp}"
    log=$(mktemp "${tmp%/}/bbpr-make.XXXXXX")
    if ! (cd "$top" && make) > "$log" 2>&1; then
        tail -n "$LOG_LINES" "$log" >&2
        fail 4 "make failed. The last $LOG_LINES lines are above. The full log is in $log"
    fi
    rm -f "$log"

    # The default target often formats code and tidies go.mod. Changes it makes
    # are not on origin, so the pull request would not show them.
    after=$(git status --porcelain)
    if [ "$after" != "$before" ]; then
        git status --short >&2
        fail 5 "make passed, but it changed the files above. Commit and push them, then run bbpr again."
    fi
    echo "make: passed"
else
    echo "make: skipped, because the repository has no Makefile"
fi

remote_sha=$(git ls-remote --heads origin "refs/heads/$branch" | cut -f1) ||
    fail 1 "could not reach origin to check for branch '$branch'."
[ -n "$remote_sha" ] ||
    fail 3 "origin does not have branch '$branch'. Push it first: git push -u origin $branch"

local_sha=$(git rev-parse HEAD)
if [ "$local_sha" != "$remote_sha" ]; then
    echo "bbpr.sh: warning: local '$branch' is at ${local_sha:0:7}, but origin is at ${remote_sha:0:7}." >&2
fi

# Percent-encode the branch for the query string. Keep '/' as it is, the same
# as the link Bitbucket prints after a push.
encoded=""
i=0
while [ "$i" -lt "${#branch}" ]; do
    char="${branch:$i:1}"
    case "$char" in
        [A-Za-z0-9._~/-]) encoded="$encoded$char" ;;
        *) encoded="$encoded$(LC_ALL=C printf '%%%02X' "'$char")" ;;
    esac
    i=$((i + 1))
done

link="https://bitbucket.org/$repo_path/pull-requests/new?source=$encoded&t=1"

# Shuffle the first PICK places only (Fisher-Yates). Each name has the same
# chance to land in any of them.
pool=("${REVIEWERS[@]}")
count=${#pool[@]}
i=0
while [ "$i" -lt "$PICK" ]; do
    j=$((i + RANDOM % (count - i)))
    swap="${pool[$i]}"
    pool[$i]="${pool[$j]}"
    pool[$j]="$swap"
    i=$((i + 1))
done

suggested="${pool[0]}"
i=1
while [ "$i" -lt "$PICK" ]; do
    suggested="$suggested, ${pool[$i]}"
    i=$((i + 1))
done

echo "Pull request: $link"
echo "Suggested reviewers: $suggested"

if [ "$open_link" -eq 1 ]; then
    if command -v open > /dev/null 2>&1; then
        open "$link"
    elif command -v xdg-open > /dev/null 2>&1; then
        xdg-open "$link" > /dev/null 2>&1
    else
        echo "bbpr.sh: no browser opener found. Open the link above by hand." >&2
    fi
fi
