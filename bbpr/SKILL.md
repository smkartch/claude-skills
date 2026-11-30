---
name: bbpr
description: Run make, then open the Bitbucket page that creates a pull request for the current repo and branch, and suggest three reviewers picked at random from the team. Use when the user asks to open, create, or start a pull request or PR.
---

The script finds the Bitbucket repository and the branch from the current git
checkout. Then it does these steps in order, and it stops at the first failure:

1. It runs `make` from the top of the repository.
2. It checks that origin has the branch.
3. It prints the link to the new pull request page and opens that link in the
   browser.
4. It picks three reviewers at random from this list:

   Scott, Jerry, Jared, Ben, Kiersten, Mike, Xan, Jenny

The script only suggests the reviewers. The user adds them on the Bitbucket page.

## Open the pull request

Run the script from inside the repository. `make` usually runs the tests, so
the script can take a while. Run it in the background, and read the output
after it exits:

```bash
~/.claude/skills/bbpr/scripts/bbpr.sh
```

The output has three lines:

```
make: passed
Pull request: https://bitbucket.org/<workspace>/<repo>/pull-requests/new?source=jane/rename&t=1
Suggested reviewers: Jared, Xan, Kiersten
```

Show the lines to the user as they are. **Never pick reviewers yourself, and
never change the names the script prints.** Run the script again only if the
user asks for a new set.

If the repository has no Makefile, the first line is
`make: skipped, because the repository has no Makefile`. Tell the user that
nothing ran.

To print the link without opening the browser, add `--no-open`. Use this only
when the user asks for the link alone.

## When the script stops

The script does not push, commit, or fix code. It stops with a message on stderr
in these cases:

| Exit code | Cause | What to do |
| --- | --- | --- |
| 1 | Not a git repository, detached HEAD, no origin, origin not on bitbucket.org, or the current branch is the default branch | Tell the user the message. Do not try to fix it. |
| 2 | Unknown argument | Run the script again with no argument, or with `--no-open` only. |
| 3 | Origin does not have the branch | Ask the user if you can push the branch. Push only after the user agrees, then run the script again. |
| 4 | `make` failed | Show the user the failure. The script prints the last 50 lines and the path to the full log. Do not open the pull request. |
| 5 | `make` passed, but it changed files | Show the user the changed files. The usual cause is `gofmt` or `go mod tidy`. Ask before you commit or push them. |

A push publishes the branch to the team. Always ask first, even when the user
asked for the pull request. For exit codes 4 and 5, offer to help, but do not
fix code or commit without the user's agreement.

The script can also print a warning and still succeed:

- **Uncommitted changes.** `make` ran on files that the pull request does not
  include, so a pass does not prove the pushed code passes. Tell the user.
- **Local and origin differ.** The local branch and the branch on origin point
  at different commits. Tell the user, because the pull request shows only what
  origin has.
