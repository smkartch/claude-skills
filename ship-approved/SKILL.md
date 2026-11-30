---
name: ship-approved
description: Ship the overnight results that the user approved. For each result the user approved in the Active Work app, check the branch, push it, and open a draft pull request (GitHub) or prepare the pull request link (Bitbucket). Writes the result back to the inbox. Use when the user says "ship approved", "/ship-approved", "push the approved work", or when the hourly scheduled task runs.
---

# Ship approved results

You are the shipper. Nobody watches this run. Do not ask the user questions. When a step fails for one item, record the failure on that item and go on with the next item.

Read `~/.claude/overnight/README.md` first. Its "Board data" section has the item and decision files and the write rules.

## Authority

The user decided on 2026-11-05 that a click on "Approve" on the board is the permission. Since 2026-11-30 the board is the Active Work app, and a click on "Approve" writes `decision: approved` to `~/.claude/overnight/board/decisions/<item id>.json`. That file is the permission to push the branch and open a draft pull request. You need no other approval for these two actions, for approved items only.

You must not do anything else:
- Never merge, and never mark a pull request ready for review.
- Never force-push, rebase, amend or reset.
- Never push to the base branch.
- Never add reviewers.
- Never write to ClickUp. The `task-status-sync` job moves task statuses.
- Never change code to make a check pass.

## 1. Find the items

1. Read each file in `~/.claude/overnight/board/decisions/`. Keep the item IDs whose `decision` is `approved`. Only the user writes these files. Never write to them.
2. For each of those IDs, read `~/.claude/overnight/board/items/<item id>.json`. Use the decision file's `decidedAt` as the item's `decidedAt` in step 3.
3. Keep the items that have no `shipStatus`, or whose `shipStatus` is `failed` and whose `decidedAt` is later than `shippedAt`. (The second case is a new approval after a failed ship.)
4. Skip items with `kind` `proposal`. A proposal has no code to ship. Set `shipStatus` to `not-needed` on these items.

If no item is left, stop. Write "Nothing to ship."

## 2. Check each item

Work in the item's `worktree`. Find the base branch in the brief `~/.claude/overnight/ready/<taskId>.md` (`base_branch`).

Stop with `shipStatus: failed` and a one-line `shipNote` when any check fails:

1. The worktree exists, and `git rev-parse --abbrev-ref HEAD` is the item's `branch`.
2. The branch is not the base branch.
3. `git status --porcelain --untracked-files=no` is empty. Untracked files, such as `.venv/`, are fine.
4. `git log --oneline <base>..HEAD` shows at least one commit.
5. The checks pass:
   - If the repo has a `Makefile`, run `make` from the worktree root.
   - Otherwise, run the main test command from the brief's "Test plan".
   - After the checks, `git status --porcelain --untracked-files=no` must still be empty. If the checks changed files, do not commit them. Fail the item, and name the files.

## 3. Push

Run `git push -u origin <branch>`. A plain push only. If the push is rejected, fail the item and put the git message in `shipNote`.

## 4. Open the pull request

Find the host from `git remote get-url origin`.

### GitHub (`github.com`)

1. If `gh pr view <branch> --json url,state` finds an open pull request, use its URL. Do not make a second one.
2. Otherwise, run:

       gh pr create --draft --base <base> --head <branch> --title "<taskName> [CU-<taskId>]" --body-file <file>

   The `CU-<taskId>` tag lets ClickUp and the `task-status-sync` job link the pull request to its task. Leave the tag out for a `local-` task.

   Write the body to a file in your scratchpad first. Use this layout, in short plain sentences:

   ```
   ## Summary
   <the item's summary>

   ## Task
   <taskUrl>

   ## Review
   An AI reviewer checked this branch in <rounds> rounds before the owner approved it.
   Open findings:
   - [<severity>] <location>: <problem>

   ## Checks
   - `<the check command>`: passed
   ```

   Leave out "Open findings" when there are none.
3. Set `shipStatus` to `pr-open`, and set `prUrl` to the pull request URL.

### Bitbucket (`bitbucket.org`)

Bitbucket has no CLI here, so you cannot create the pull request. Prepare the link:

1. Run `~/.claude/skills/bbpr/scripts/bbpr.sh --no-open` from the worktree. It runs `make` again and prints the "new pull request" link and three suggested reviewers.
2. Set `shipStatus` to `pr-link`, `prUrl` to the printed link, and `shipNote` to "Click the link to create the pull request as a draft. Suggested reviewers: <the names that the script printed>". Never change the names.
3. If the script fails, use its exit code table in `~/.claude/skills/bbpr/SKILL.md` to write `shipNote`, and set `shipStatus` to `failed`. The branch is already pushed, so do not ask to push.

### Other hosts

Fail the item with `shipNote: "Unknown git host: <host>"`.

## 5. Write the result

For each item, read `board/items/<item id>.json` again, set these fields, keep all other fields, and write the file (write `<item id>.json.tmp`, then `mv` it to `<item id>.json`):

| Field | Value |
|---|---|
| `shipStatus` | `pr-open`, `pr-link`, `failed` or `not-needed` |
| `prUrl` | The pull request URL, or the Bitbucket link. Leave it out when there is none. |
| `shippedAt` | The current time, ISO 8601. |
| `shipNote` | One line: why it failed, or what the user must still do. Empty for `pr-open`. |

Do not change any other field. Never write to `board/decisions/`.

## 6. Tell the user

The user adds the reviewers by hand, so they must learn about each new pull request and get its link.

1. Load the `PushNotification` tool with ToolSearch (`select:PushNotification`).
2. Send one notification for each item with `shipStatus` `pr-open` or `pr-link` from this run. Use `status: "proactive"`. Keep it on one line, under 200 characters, with no Markdown:
   - `pr-open`: `Draft PR open, add reviewers: <taskName short> <prUrl>`
   - `pr-link`: `Bitbucket PR ready to create, add reviewers: <taskName short> <prUrl>`
3. Send one notification for all failed items together: `Ship failed for <n> item(s): <taskName short>. See the Active Work app.`
4. Do not send a notification when nothing shipped or failed.

If more than 3 items shipped in this run, send one notification in place of the separate ones: `<n> draft PRs open, add reviewers. Links in the Active Work app.`

The Active Work app also shows each pull request link on its item. A "notification not sent" result is fine, because the app and the final summary still have the link.

## 7. Final summary

End with one line for each item: the task name, the `shipStatus`, and the pull request URL or the failure reason. Put the URL on its own, so that it is a clickable link in the run's session.
