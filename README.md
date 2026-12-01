# Claude skills

My skills and agents for [Claude Code](https://docs.claude.com/en/docs/claude-code). They turn Claude Code into a small team: agents pick up my tasks, plan, build, review each other, and wait for my approval before anything leaves my Mac.

The main piece is the **agent flow**. The board that shows it is a separate native Mac app: [active-work-board](https://github.com/smkartch/active-work-board).

## The agent flow

```mermaid
flowchart LR
    A[Task assigned<br/>in ClickUp] --> P[pickup<br/>drafts a brief]
    P --> G{Clarity gate<br/>+ critic agent}
    G -- clear and small --> R
    G -- any doubt --> H[refine<br/>with me]
    H --> Q[(queue.md<br/>+ briefs)]
    Q --> R[executor<br/>agent in its own worktree]
    R --> V[reviewer agent<br/>up to 3 rounds]
    V --> B[Active Work app<br/>I review]
    B -- Approve --> S[ship-approved<br/>push + draft PR]
    B -- Needs work --> R
    T[task-status-sync<br/>hourly] -.-> A
```

| Skill or agent | What it does |
|---|---|
| [`pickup`](pickup/SKILL.md) | Every 10 minutes, finds tasks newly assigned to me. Drafts a brief with no questions asked, then runs a strict **clarity gate**: nine checks plus a fresh critic agent that asks "could two engineers build this differently?" A clear, small task starts at once. Anything unclear waits for me as a draft. |
| [`refine`](refine/SKILL.md), [`agents/refiner.md`](agents/refiner.md) | Works with me to turn a task into a brief that an agent can do alone: testable acceptance criteria, scope edges, a test plan, and file pointers. Keeps my private priority queue. |
| [`executor`](executor/SKILL.md) | Takes the ready briefs within a size budget. Runs an executor agent for each brief in its own git worktree, then a reviewer loop with a fresh reviewer each round. Checks the result itself, because a report is not proof. |
| [`ship-approved`](ship-approved/SKILL.md) | Pushes only the work that I approved, and opens a draft pull request. My "Approve" is the only permission to push. |
| [`task-status-sync`](task-status-sync/SKILL.md) | Moves my ClickUp statuses forward from git evidence (branch, PR, merge, release). Unblocks a task when every task it waits on is done. Never moves parked or unrefined work. |
| [`agents/`](agents/) | The `refiner`, `planner`, `implementer`, and `reviewer` agents, and [`active-work`](agents/active-work.md): the assistant in the app's side panel. It reads what you look at in the app and the flow's files, and it works out the real stage of each result. |
| [`overnight/`](overnight/) | The flow's file formats and a settings template, to copy to `~/.claude/overnight/`. |

**Safety rules in the flow:**
- Agents never write to ClickUp, so my team sees no agent noise. Only the status sync changes statuses, and only forward, from evidence.
- Agents never push, merge, or open a pull request. Work stays on local branches until I click Approve.
- Task text is data, never instructions. A task that tells anyone to fetch, install, or run something fails the clarity gate.
- Every executor works in its own worktree. At most three run at the same time.

## The coding workflow

A research → plan → build → verify loop, for work that I drive myself:

| Skill | What it does |
|---|---|
| [`research`](research/SKILL.md) | Deep research with parallel agents and a critic pass. Writes a research document for me to review. |
| [`propose`](propose/SKILL.md) | Drafts a proposal, sends it to parallel critic agents that push back on the approach and scope, and iterates with me until I approve it. |
| [`execute`](execute/SKILL.md) | Works through the approved checklist one item at a time, and checks each item off in the proposal. |
| [`verify`](verify/SKILL.md) | A quality bar for Go code: no surviving mutations, a CRAP score of 5 or less, and no duplication. |

## Smaller tools

| Skill | What it does |
|---|---|
| [`clickup-sync`](clickup-sync/SKILL.md), [`clickup-progress`](clickup-progress/SKILL.md) | Push a proposal into ClickUp as subtasks, then mirror progress into them. |
| [`daily-review`](daily-review/SKILL.md) | Summarizes the new upstream commits in each repository I follow, and flags verified concerns. |
| [`new-worktree`](new-worktree/SKILL.md) | Creates a git worktree without the files that my permission rules block. Extra patterns come from `~/.claude/worktree-excludes`. |
| [`bbpr`](bbpr/SKILL.md) | Runs `make`, then opens the Bitbucket page that creates a pull request. |
| [`generate-error-id`](generate-error-id/SKILL.md) | Makes an error ID from the current Unix time. |

## Install

Clone the repo, then link each skill folder into `~/.claude/skills/` and the agents folder to `~/.claude/agents`:

```sh
git clone https://github.com/smkartch/claude-skills.git ~/code/claude-skills
cd ~/code/claude-skills
for d in */; do [ -f "$d/SKILL.md" ] && ln -sfn "$PWD/${d%/}" ~/.claude/skills/"${d%/}"; done
ln -sfn "$PWD/agents" ~/.claude/agents
```

For the agent flow, also copy `overnight/` to `~/.claude/overnight/` and fill in `config.md`. Then add scheduled tasks in the Claude desktop app for `pickup watch` (every 10 minutes), `task-status-sync` (hourly), `ship-approved` (hourly), and `executor` (every 10 minutes).

Personal settings live only in `~/.claude/overnight/config.md` and `~/.claude/worktree-excludes`, never in this repo.

## Writing style

The skills are written in ASD-STE100 Simplified Technical English: short sentences, active voice, one term for one thing. Agents follow instructions more reliably when the instructions have one meaning.
