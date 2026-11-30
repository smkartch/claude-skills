#!/bin/sh
# Creates a sparse git worktree without the files that the Write deny rules in
# ~/.claude/settings.json block. Prints the absolute worktree path.
#
# Usage: new-worktree.sh <branch> [base]
set -eu

if [ $# -lt 1 ]; then
	echo "usage: new-worktree.sh <branch> [base]" >&2
	exit 2
fi

branch=$1
repo=$(git rev-parse --show-toplevel)

default_base() {
	git -C "$repo" symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null && return
	for candidate in master main; do
		if git -C "$repo" show-ref --verify --quiet "refs/heads/$candidate"; then
			echo "$candidate"
			return
		fi
	done
	echo HEAD
}

base=${2:-$(default_base)}
path="$(dirname "$repo")/$(basename "$repo")-${branch##*/}"

if [ -e "$path" ]; then
	echo "new-worktree: $path already exists" >&2
	exit 1
fi

if git -C "$repo" show-ref --verify --quiet "refs/heads/$branch"; then
	git -C "$repo" worktree add --quiet --no-checkout "$path" "$branch"
else
	git -C "$repo" worktree add --quiet --no-checkout -b "$branch" "$path" "$base"
fi

# Keep these patterns in step with the Write(...) deny rules in
# ~/.claude/settings.json. A pattern without a slash matches at any depth.
# Extra patterns, one per line, come from ~/.claude/worktree-excludes when it exists.
# Keep that file out of public repos if its patterns name private things.
extra=""
if [ -f "$HOME/.claude/worktree-excludes" ]; then
	extra="$(grep -v '^[[:space:]]*#' "$HOME/.claude/worktree-excludes" | grep -v '^[[:space:]]*$' || true)"
fi
# shellcheck disable=SC2086
set -f
git -C "$path" sparse-checkout set --no-cone \
	'/*' \
	'!config*.json' \
	'!*secrets*' \
	$extra
set +f

git -C "$path" reset --quiet --hard HEAD

echo "$path"
