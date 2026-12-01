# Agent flow

Copy this folder to `~/.claude/overnight/`, then copy `config.example.md` to `config.md` and fill it in. The skills read both files. Keep `~/.claude/overnight/` out of public repos: it holds your queue, briefs, and board data.

This folder holds the private state of the agent flow. Nothing here goes to ClickUp.

## Parts

| Part | Status | What it does |
|---|---|---|
| `refiner` agent | Built | Turns ClickUp tasks into ready briefs in `ready/`. You run it during the day. |
| `executor` skill | Built | `~/.claude/skills/executor/SKILL.md`. Picks ready briefs within a size budget, runs an executor for each brief in its own worktree (at most 3 at the same time), runs the reviewer loop (at most 3 rounds) and writes the results to the page. Start it by hand with `/executor`, or `/executor budget 10` for a larger run. |
| Executor schedule | Built | Desktop scheduled task "Executor", every 10 minutes from 8 AM to 6:50 PM, Monday to Friday, in Auto mode. A run with no ready brief stops at once. The Claude desktop app must be open. `pickup` starts it at once for a clear task, and the Active Work app's "Run now" button starts it for one ready task. It runs the skill. Use "Run now" in the app's Scheduled section to run it at any time. |
| `ship-approved` skill | Built | `~/.claude/skills/ship-approved/SKILL.md`. For each approved item: checks the branch, pushes it, and opens a draft PR (GitHub) or prepares the PR link (Bitbucket). Sends a notification with the link. Start it by hand with `/ship-approved`. |
| Shipping schedule | Built | Desktop scheduled task `ship-approved`, every hour from 9 AM to 5 PM, Monday to Friday, in Auto mode. |
| `task-status-sync` skill | Built | `~/.claude/skills/task-status-sync/`. Moves your ClickUp tasks forward: in progress (branch or commits), in review (open PR), code complete (merged), done/live (released, where a release signal is set). Settings in `config.md`. Log in `status-sync-log.md`. Start it by hand with `/task-status-sync`. |
| Status sync schedule | Built | Desktop scheduled task `task-status-sync`, at half past each hour from 8:30 AM to 6:30 PM, Monday to Friday. |
| `pickup` skill | Built | `~/.claude/skills/pickup/SKILL.md`. Picks up tasks that were just assigned to you. Drafts a brief with no questions asked, runs a strict clarity gate (checks plus a fresh critic agent), and starts an agent at once when the brief passes and `auto-start` is `on`. Otherwise it leaves a draft brief and a "Brief:" line in "Needs you". Run it by hand with `/pickup <ClickUp link>`. Settings in the "Pickup" section of `config.md`. Seen tasks in `pickup-seen.md`. |
| Pickup watcher | Built | Desktop scheduled task `pickup-watch` ("Pickup watcher"), every 10 minutes from 8 AM to 6:50 PM, Monday to Friday. It runs `/pickup watch`. Most runs make one ClickUp call and stop. |
| Active Work app | Built | `~/Applications/Active Work.app`, a native Mac app. Source and build script: <https://github.com/smkartch/active-work-board>. It reads the board files (see "Board data"). It has three views: "Now" (what needs you, running agents, and your tasks by lane), "To review" (results) and "Queue". The `task-status-sync` job writes the task files each hour. |

## Privacy rule

The agent flow reads shared ClickUp tasks. It never writes to them: no comments, no status changes, no tags.
Work becomes public only when you click "Approve" on the page. Then the shipper pushes the branch and opens a draft PR. You add the reviewers.
The only ClickUp writes come from the separate `task-status-sync` job. It moves task statuses forward from git and PR evidence, and it changes nothing else.
All agent output goes to this folder. The Active Work app shows it on your Mac only.

## Size budget

Each run has a budget of 6 points. A brief costs points by its `size`: small = 1, medium = 2, large = 3.
The run goes down the queue and takes each ready brief that still fits. Rework from the inbox goes first and uses the same budget.
To change the budget of each run, change the number in `~/.claude/skills/executor/SKILL.md` and in the scheduled task.

## Files

- `config.md`: your settings. The refiner writes it on its first run. It holds:
  - your ClickUp user ID,
  - the team space or spaces to search,
  - the folders that hold your repos,
  - the default base branch.
- `queue.md`: your priority list. It is private, and the refiner keeps it for you. The format follows.
- `ready/<task id>.md`: one brief for each refined task. The format follows.

## Queue format (`queue.md`)

The queue is the priority list for the executor. It is a local file, so your team never sees it.
The order is the priority: the first line is the most important task.

```markdown
# Queue

1. 86b0abc12 — Reject empty ZIP codes in the parser
2. local-retry-backoff — Add backoff to the export retry loop
3. 86b0def34 — Split the loader package
```

- Each line holds a task ID and the task name.
- A task ID that starts with `local-` is an idea with no ClickUp task.
- The dispatcher goes down the queue. It takes each task that has a brief with `status: ready`, and it skips the others.
- You can edit this file by hand, or ask the refiner to change the order.

## Brief format (`ready/<task id>.md`)

```markdown
---
task_id: 86b0abc12
task_name: Reject empty ZIP codes in the parser
task_url: https://app.clickup.com/t/86b0abc12
repo: ~/code/example-repo
base_branch: main
size: small            # small | medium | large
mode: implement        # implement | propose-then-implement | propose-only
model: sonnet          # sonnet | opus
effort: medium         # low | medium | high
status: ready          # draft | ready | taken | done | parked
branch:                # set by the executor when it starts, for example jane/app-skeleton
refined_at: 2026-11-04
---

## Goal
## Acceptance criteria
## Out of scope
## Test plan
## Notes for the executor
## Open questions
```

For an idea with no ClickUp task, `task_id` is `local-<short-name>`, and `task_url` is empty.

A brief can have the status `ready` only when "Open questions" is empty.
The dispatcher takes only briefs with the status `ready`. It sets `taken` when it starts and `done` when the item is in the inbox.

## Board data

The Active Work app (`~/Applications/Active Work.app`, source: <https://github.com/smkartch/active-work-board>) reads these local files every 5 seconds. They are the only source of truth. 

All board files are in `~/.claude/overnight/board/`. Each file has one writer, so two jobs never change the same file:

| Folder | One file for each | Written by | Read by |
|---|---|---|---|
| `work/<task id>.json` | ClickUp task assigned to the user | `task-status-sync`, and `pickup` (only its `needsMe` field) | the app |
| `items/<item id>.json` | result of the executor | `executor` (new items, `rerunOn`), `ship-approved` (ship fields) | the app, `ship-approved`, `task-status-sync`, `daily` |
| `decisions/<item id>.json` | decision by the user | **the app only** | `ship-approved`, `executor`, `task-status-sync`, `daily` |

The app builds the queue view from `queue.md` and the front matter of the briefs in `ready/`. There is no queue file to sync. A brief with `status: taken` shows as "agent running".

### How to write a board file

- Read the file just before you change it. Change only your own fields. Keep the other fields as they are.
- Write the whole JSON object to `<name>.json.tmp` in the same folder, then rename it to `<name>.json` with `mv`. The app then never reads a half-written file.
- Write times as ISO 8601 strings.
- **Never write to `board/decisions/`.** Only the user writes decisions, with the app. A decision of `approved` is the user's permission to push the branch and open a draft pull request.

### Task files (`work/<task id>.json`)

| Field | Type | Meaning |
|---|---|---|
| `taskId`, `taskName`, `taskUrl` | string | The ClickUp task. |
| `lane` | `active` \| `blocked` \| `waiting` \| `watching` \| `parked` | The group in the app. |
| `clickupStatus` | string | The ClickUp status name. |
| `note` | string | One short line of context. Written only when the file is new. |
| `needsMe` | string | Empty, or one sentence that says what the user must do. A non-empty value puts the task in "Needs you". A value that starts with "Brief:" shows a "Refine in Claude" button. |
| `agent` | string | Empty, or what an agent does on the task now. |
| `blockedBy` | string | For a `blocked` task: its open blockers. |
| `updatedAt` | string | The time of the last sync. |

### Result files (`items/<item id>.json`)

The item ID is `<runDate>-<task_id>`, with `-rework` added for a rework.

| Field | Type | Meaning |
|---|---|---|
| `taskId`, `taskName`, `taskUrl` | string | The ClickUp task. |
| `repo`, `branch`, `worktree` | string | Where the work is. `worktree` is an absolute path. |
| `kind` | `change` \| `proposal` | A code change, or a proposal with no code. |
| `verdict` | `ready` \| `needs-changes` \| `stuck` \| `failed` | The last reviewer verdict. |
| `rounds` | number | The number of review rounds. |
| `model`, `effort` | string | What the executor used. |
| `summary` | string | 2–4 sentences: what changed and why. |
| `findings` | array of `{location, problem, severity}` | Open reviewer findings. |
| `proposal`, `proposalPath` | string | The full proposal in Markdown, and its absolute path. |
| `runDate` | `YYYY-MM-DD` | The date that the run started. |
| `createdAt` | string | When the item was written. The app sorts on it. |
| `shipStatus` | `pr-open` \| `pr-link` \| `failed` \| `not-needed` | Written by the shipper. |
| `prUrl`, `shippedAt`, `shipNote`, `prCreated` | string, string, string, boolean | Written by the shipper. `prCreated` is true when the user created a Bitbucket pull request from the link. |
| `rerunOn` | string | Set by the executor when it starts a rework of this item. |

### Decision files (`decisions/<item id>.json`)

| Field | Type | Meaning |
|---|---|---|
| `decision` | `new` \| `approved` \| `needs-work` \| `on-hold` \| `rejected` \| `done` | An item with no decision file is `new`. |
| `note` | string | The user's note. The next executor run gives it to the executor for `needs-work`. |
| `decidedAt` | string | When the user decided. |

`on-hold` means the work is good, but the user waits for someone else. The shipper and the executor ignore on-hold items. `done` means nothing else needs to happen, for example after a merge or a deploy. No job acts on a done item.
