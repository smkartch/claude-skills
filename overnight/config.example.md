# Overnight flow settings

Copy this file to `~/.claude/overnight/config.md` and fill in your values. The refiner can also write it for you on its first run. Keep the real file out of public repos.

## Task source

- There is no ClickUp priority list. The queue is local: `queue.md` gives the order, and the briefs in `ready/` give the status.
- The user names the tasks to refine, one at a time or as an epic link.

## Team space (read only)

- Workspace: <ClickUp workspace ID>
- Space: <space name> (<space ID>)
- The privacy rule applies to all tasks in this space. Do not comment, and do not change status, tags, assignees or dates.
- One exception: the `task-status-sync` job moves task statuses forward from evidence. See "Status sync" below.

## Readiness rules

Agents and the refiner use these rules before they pick up a task.

- A task is ready only when it has an approved brief in `ready/` and is in the run order in `queue.md`. An assigned task alone is not ready.
- The ClickUp status `needs refinement` means "not ready for engineering work." Do not run a task with this status. Do not run a task whose parent or initiative has this status.
- Do not run a task in a parked project.

## Parked projects

The refiner does not refine these projects, and agents do not run them. Remove a line to unpark a project.

- <project name> — initiative <task ID>, and all of its subtasks. On hold. (Parked <date>.)

## Watch-only tasks

These tasks stay assigned to the user, but they are not engineering work. The user only keeps track of work that someone else does. Agents do not run them, and the refiner does not refine them. The Active Work app shows them under "Watching."

- <task ID> — <task name>. <who does the work>. (Added <date>.)

## Pickup

Settings for the `pickup` skill and the 10-minute watcher.

- auto-start: report
  - `report`: draft briefs and run the clarity gate, but never start an agent. `on`: start an agent at once on each task that passes the gate.
- max auto-starts per day: 3

## Active Work app

Settings for the native app (<https://github.com/smkartch/active-work-board>).

- refine folder: ~/code
  - "Refine in Claude" opens a new Claude Code session in this folder.

## Repos

- Repo folder: `~/code`
- Default base branch: `main`
- Branch prefix: `<your first name>` (the executor names branches `<prefix>/<short name of the change>`)

## Status sync

- mode: report
  - `report` lists the changes and changes nothing. `apply` makes the changes. Change it to `apply` when the reports look right.
- repo roots: `~/code`
- release signals (when a merge is live). A repo that is not listed never goes to `done/live`.
  - Examples of the format:
    - `some-repo: tag v*` — live when a tag that matches `v*` contains the merge.
    - `other-repo: tag release-*`

## Local tools

List what a night agent can and cannot use on this Mac, so briefs do not ask for tools that are missing.

- Python: <version and path>
- Docker: <path, or "not installed">
