---
name: new-worktree
description: Create a git worktree for a task without the files that the permission deny rules block, such as config*.json. Use it before you start a background planner, when the user asks for a worktree, or when `git worktree add` fails with "Operation not permitted".
---

# New worktree

The deny rules in `~/.claude/settings.json` block writes to `config*.json` and other secret files. The sandbox applies these rules to every command, so a plain `git worktree add` fails when the repository tracks one of these files.

This skill makes a sparse worktree. The worktree has every tracked file except the blocked files. Git marks the blocked files as skip-worktree, so `git status` stays clean and a commit does not delete them.

## Steps

1. From inside the repository, run:

       sh ~/.claude/skills/new-worktree/new-worktree.sh <branch> [base]

   - `<branch>`: use the team convention `<first name>/<short-task-name>`, for example `jane/async-file-publisher`. If the branch already exists, the script uses it.
   - `[base]`: the branch to start from. The default is the repository's default branch.
   - The script prints the absolute worktree path. The worktree is next to the repository, as `<repo>-<last part of the branch>`.
2. To start a background agent in the worktree, run:

       cd <path> && claude --bg --agent <agent> --name "<name>" "<prompt>"

## Notes

- The worktree has no `config*.json` files. A command that needs one, such as `make integration-up` or `go run ./examples/counter`, does not work there. Unit tests do not need them.
- To remove a worktree, run `git worktree remove <path>`. Keep the branch, unless the user asks you to delete it.
- Keep the patterns in the script in step with the `Write(...)` deny rules in `~/.claude/settings.json`.
