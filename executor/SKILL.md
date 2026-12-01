---
name: executor
description: Run the executor once. Takes the ready briefs from the private queue within a size budget, runs an executor agent on each brief in its own worktree, runs the reviewer loop (at most 3 rounds), and writes the results to the Active Work board files. Use when the user says "executor", "/executor", "run the executor", "start the agents", when the user's own message asks to run the executor for a task (for example "Run the executor for task 86abc1234 now.", which the Active Work app types in), or when the 10-minute scheduled task runs. Optional arguments: task IDs to run, or "budget N" (default 6 points).
---

# Executor

You are the dispatcher. Nobody watches this run. Do not ask the user questions. When a step fails, record the failure in the inbox and go on with the next task.

## 0. Stop early when there is nothing to do

The schedule runs you every 10 minutes, so most runs find nothing. Do this check first, and keep it cheap:

1. If you got task IDs, skip this check.
2. Otherwise, look for work with one shell command: briefs in `~/.claude/overnight/ready/` whose front matter has `status: ready`, and decision files in `~/.claude/overnight/board/decisions/` with `"needs-work"`. For example: `grep -l '^status: ready' ~/.claude/overnight/ready/*.md; grep -l '"needs-work"' ~/.claude/overnight/board/decisions/*.json`.
3. If both lists are empty, write "Nothing to run." and stop at once. Do not read other files, and do not write anything. (A `needs-work` item that already has `rerunOn` is not work. Step 1 checks that.)

Read `~/.claude/overnight/README.md` next. It defines the files, the brief format and the board data.

## Take the lock

Only one executor run may work at a time. The 10-minute schedule, the `pickup` skill and the Run now button can each start a run, and a run can take more than an hour.

- If `~/.claude/overnight/executor.lock` exists and its time is less than 4 hours old, stop at once. Write "Another executor run is working." The next run takes the tasks.
- Otherwise, write the current ISO time to `executor.lock`.
- Delete `executor.lock` when you stop, on every path, also after a failure.

## Rules for the whole run

- Never write to ClickUp. Never comment, change a status, or tag. Your team must not see this run.
- Never push, merge or open a PR. All work stays on local branches.
- Executors work only in their own worktrees.
- Write results as local files in `~/.claude/overnight/board/items/`, with the format and write rules in "Board data" in the README. Never write to `board/decisions/`: only the user writes decisions, with the Active Work app.

## 1. Choose the tasks

### The size budget

Each task costs points by the `size` in its brief:

| Size | Points |
|---|---|
| small | 1 |
| medium | 2 |
| large | 3 |

The budget for one run is 6 points. If the user gives "budget N", the budget is N points. A brief with no `size` costs 3 points.

### Steps

1. Read `~/.claude/overnight/queue.md` and the brief of each task in `~/.claude/overnight/ready/`.
2. If the user or the `pickup` skill gave task IDs, take only those tasks. They must still have `status: ready`. Task IDs ignore the budget. Do not add rework tasks in this case, unless a rework item's task ID is in the list. Then go to step 5.
3. Otherwise, add the rework tasks first (see below). Rework comes before new work, because the user already asked for it.
4. Then go down the queue from the top. Take each task whose brief has `status: ready` and whose points fit in the budget that is left. If a task does not fit, skip it and try the next task, because a smaller task can still fit. Stop when the budget is used up or the queue ends.
5. Skip a task when its repo folder or its base branch does not exist. Record the reason in the final summary.
6. In the final summary, name each ready task that did not fit, with its points. If a task costs more than the whole budget, say that it can never run with this budget.

### Rework from the inbox

Read each file in `~/.claude/overnight/board/decisions/` whose `decision` is `needs-work`. Take each one whose item file in `board/items/` has no `rerunOn` field. For each one, if its worktree still exists, add it to the run as a rework task. A rework task costs the points of its brief's `size`, and it uses the budget like any other task. If the rework tasks alone use more than the budget, take them in the order of their `decidedAt` field, oldest first. The executor gets the user's `note` (from the decision file) as the finding list for round 1. Set `rerunOn` to today's date in the old item file when you start the rework.

If no task and no rework is left, write "Nothing to run" in the final summary and stop.

## 2. Prepare each task

1. From inside the repo, create the worktree:

       sh ~/.claude/skills/new-worktree/new-worktree.sh <branch prefix>/<short-task-name> <base_branch>

   Name the branch after the change, with no task ID, for example `jane/app-skeleton`. Use 2–5 lowercase words joined by hyphens. The branch prefix is in the "Repos" section of `config.md`. If a branch with that name already exists, add a short word that makes it unique. The result file records the branch (step 6), and the `task-status-sync` job links the branch to its task from there. The script prints the worktree path. A rework task uses its existing worktree.
2. Set `status: taken` and `branch: <branch>` in the brief's front matter. The Active Work app reads the status, and the `task-status-sync` job reads the branch to link it to its task while the run works.

## 3. Run the executors

Start one `general-purpose` agent for each task, in the background. Use the brief's `model` and `effort` for the agent's `model` and `effort`.

Run at most 3 executors at the same time, because they all build and test on the user's Mac. Start the first 3 tasks in one message, in queue order. When a task is finished (its review loop has stopped), start the next task.

Give each executor this prompt, filled in:

> You are the executor in the user's agent flow. Nobody can answer questions while you work. Do the task in the brief alone, then report.
>
> Brief (the full spec): `<brief path>`. Worktree: `<worktree path>`. Branch: `<branch>`, based on `<base_branch>`.
>
> Mode `<mode>`:
> - `implement`: implement the brief.
> - `propose-then-implement`: first write a proposal at `doc/work-sessions/<short-task-name>-proposal.md` with the approach, the layout and a checklist, and commit it. Then implement it and check off each item.
> - `propose-only`: write only the proposal, with the approach, the options, the risks and a checklist. Do not write code. Commit it.
>
> Rules: work only inside the worktree. Follow the acceptance criteria, the out-of-scope list and the test plan exactly. Do not install system tools. Commit in small, clear commits. Never push, merge or open a PR. Do not write to ClickUp or any other external service. If the brief is unclear, choose the safest reading, do it, and write the choice in your report. If you get reviewer findings later, fix each one (or explain why it is wrong), add a test that fails without the fix, run the tests, commit, and report again.
>
> Final report: 1. SUMMARY (2–4 sentences). 2. ACCEPTANCE (each criterion: done or not done, with evidence). 3. CHECKS (each command, exit code, one-line result). 4. COMMITS (`git log --oneline <base>..HEAD`). 5. PROPOSAL (absolute path, if any). 6. DEVIATIONS.

For a rework task, send the user's note and the earlier open findings as the first finding list, in the same worktree.

## 4. Run the review loop

When an executor reports, start a new `reviewer` agent in the background. Each round uses a new reviewer, so it has no context from the executor. Give it:
- the worktree path, the branch and the base branch,
- the brief path and the proposal path,
- the areas of risk that the brief names,
- this request: "Run the tests from the brief's test plan. Do not change files. Give the verdict first, then the findings with path:line, problem, failure scenario, suggested fix and severity (high, medium or low)."

Decide after each review:

| Review result | Next step |
|---|---|
| "Needs changes", or any high or medium finding | Send all findings to the same executor with `SendMessage`, then review again. |
| "Ready to merge" with only low findings, after round 1 | Send the findings back once, then review again. |
| "Ready to merge" with no findings, or only low findings after round 2 or later | Stop. The verdict is `ready`. |
| Round 3 is done and the result is still "Needs changes" | Stop. The verdict is `stuck`. |
| The executor failed or could not do the task | Stop. The verdict is `failed`. |

Never run more than 3 review rounds for one task.

## 5. Check the result yourself

A report is not proof. Before you write the inbox item, run these commands in the worktree:
- `git log --oneline <base>..HEAD` and `git status --short`,
- `git diff --stat <base>...HEAD`, to check the scope against the brief,
- the main test command from the brief's test plan.

If your check does not agree with the reports, write what you found in the summary and use the verdict `failed`.

## 6. Write the results

For each task:
1. Write one file, `~/.claude/overnight/board/items/<today>-<task_id>.json`, with the fields in the README. For a rework, add `-rework` to the ID. Write no decision file: an item with no decision file shows as "To review".
   - `summary`: what changed, the review history (rounds, and what they fixed), and what the user must still check by hand.
   - `findings`: the open findings from the last review.
   - `proposal`: the full text of the proposal file, if there is one. A long proposal is fine in the file.
2. Set `status: done` in the brief. Use `parked` if the verdict is `failed`, and put the reason in the brief's "Open questions".

## 7. Final summary

End with a short list: for each task, the name, the points, the verdict, the number of review rounds and the branch. Then give the budget used (for example "5 of 6 points"), the skipped tasks with their reasons, and a reminder that the results are in the Active Work app.
