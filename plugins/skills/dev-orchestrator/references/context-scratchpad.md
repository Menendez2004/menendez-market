# Context Scratchpad format

## Purpose

In multi-agent mode, Task Agents must not receive the full chat history --
only their own step's instructions plus the project state they need. The
Context Scratchpad is that state: a single tracked file the Orchestrator reads
before every step and updates after every step, instead of relying on
conversation memory.

## Location and ownership

- `.dev/orchestrator.md`, relative to the project root. Create the `.dev/`
  directory if it does not exist. This file is plain markdown so the Lead can
  open and read it directly at any time without tooling.
- Task Agent briefs and results live in `.dev/tasks/` (create it if needed),
  together with each step's integrated patch.
- Task Agent worktrees live outside the project in
  `<parent>/.<project>-orch/` (`references/worktrees.md`), never in `.dev/`.
- Plans the Orchestrator creates are saved in `.dev/plans/`, one file per
  plan (`references/execution-modes.md` -> "Saving the plan").
- Round-table briefs and panelist replies live in
  `.dev/round-table/<plan-file-name>/` (`references/round-table.md`).
- Footprint research syntheses live in `.dev/research/`, one file per step,
  written by the Orchestrator from its Research Sub-agents' replies. Each
  file starts with `Taken after: <steps Complete at that time, or "no step
  had run">` and is rewritten with a new header when refreshed.
- `.dev/tasks/_decisions.md` mirrors the `Decisions Log`: every Lead
  decision is appended there as soon as it is logged. It is the only
  shared file Task Agents read. A Task
  Agent reads only the file its brief names.
- `.dev/` holds the Lead's task, decisions and agent notes, so it must not end
  up in commits. If `.dev/` is not in `.gitignore`, ask the Lead to add it (or
  confirm they want it tracked) before the first write.
- **Only the Orchestrator writes the scratchpad.** Task Agents run in parallel
  terminals, so letting them edit one shared file would race. Each Task
  Agent writes its own `.dev/tasks/step-[N]-[short-name].result.md`; the
  Orchestrator merges it into `Task Agent Handoffs`.
- Research Sub-agents never write anything; their syntheses reach the
  scratchpad only through the Task Agent's result file.

```
<project root>/
  .dev/
    orchestrator.md
    plans/
      <YYYY-MM-DD>-<short-name>.md    # plans the Orchestrator creates (Orchestrator writes)
    tasks/
      _rules.md                       # Task Agent rules, copied once per task
      _decisions.md                   # Lead decisions, append-only (Orchestrator writes, Task Agents read)
      step-1-<short-name>.md          # brief (Orchestrator writes)
      step-1-<short-name>.result.md   # result (Task Agent writes)
      step-1-<short-name>.patch       # what the step changed, applied to the Lead's tree (Orchestrator writes)
      step-2-<short-name>.md
      ...
    research/
      step-1-<short-name>.md          # footprint research (Orchestrator writes)
      ...
```

## Format

```markdown
# Orchestrator Scratchpad

## State

<At most ~15 lines. The only section read before every launch. Recomputed
after every result from the files in .dev/tasks/, never edited from memory
(see "Recomputing State" below).>
- Mode: <single session | multi-agent, cap N>
- Complete: <step numbers>
- Running: <step: runner>
- Ready next: <step numbers, or none>
- Held: <step -> waiting on Blocked/Failed step M, or none>
- Waiting on the Lead: <open escalations, one line each, or none>
- Last updated: <YYYY-MM-DD HH:MM>

## Task

<The Lead's original task submission, verbatim.>

## Plan

Source: <Lead-provided | Planner-proposed (orch-planner, Opus), round table <run | skipped: reason>, approved by Lead on <date> | Orchestrator, simple task>
File: <.dev/plans/<YYYY-MM-DD>-<short-name>.md, for plans the Orchestrator created | none (Lead-provided)>

<The plan as a numbered list. If Lead-provided, copied verbatim -- never
reworded.>

## Dependency Map

<Per step: writes, reads, needs, hotspots, runner (terminal | inline).
Then the start preview, the co-dependencies and the concurrency cap, as
shown to the Lead (references/parallelization.md).>

## Environment

- Execution mode: <single session | multi-agent (sequential) | multi-agent (cap N)>
- User terminal: <tmux | iTerm2 | Windows Terminal | ... | fallback: <how>>
- graphify: <available (existing graph / skill / CLI) | not available>
- ponytail: <available (skill <name> | file <path>), level <level> | not available>
- Models: <planning / execution / research models actually used>
- Worktrees: <on, ROOT=<path>, WTROOT=<path> | off (<reason>)>

## Decisions Log

<Append-only. One entry per Lead decision:>
- <YYYY-MM-DD HH:MM> -- <what was asked> -> <what the Lead decided>

## Task Agent Handoffs

<One subsection per step, in the form:>

### Step <N>: <short step title>
- Runner: <terminal orch-s<N>-<short-name> | inline>
- Brief: .dev/tasks/step-<N>-<short-name>.md
- Research: .dev/research/step-<N>-<short-name>.md
- Owned files: <paths>
- Worktree: <path> (base <snapshot sha>) | removed | none (worktrees off)
- Integrated: <.dev/tasks/step-<N>-<short-name>.patch | not yet | rejected: <ownership | apply check>: <paths>>
- Status: <Running | Complete | Blocked | Failed>
- Result: <files touched, research used (graphify yes/no, ponytail yes/no), notes>

## Final Checks

<Filled once, after every step is complete. One line per check:>
- <command> -> <ok | failed: short summary>
```

## Update discipline

- **Before** launching a Task Agent or starting a step yourself, read only:
  `## State`, that step's entry in `## Dependency Map`, the handoffs of the
  steps in its `Needs`, and the `Decisions Log` entries that affect it. Do
  not re-read the whole file: the append-only sections grow with every
  step. Put in the step's brief only the scoped context the brief template
  asks for (task goal, relevant decisions, output of the steps it needs,
  key findings of that step's research). Never paste the whole scratchpad
  or the chat history into a brief.
- When merging a result file, keep the handoff short: status, files touched,
  one line per research conclusion, and the notes for next steps.
- **After** every result: merge it, append to `Decisions Log` if a Lead
  decision was involved, touch the result's `.merged` marker, and rewrite
  `## State`.
- Never delete history from `Decisions Log` or `Task Agent Handoffs` -- both
  are append-only, so the Lead can always reconstruct how the project got to
  its current state.

## Recomputing State

`## State` must match the files, not the Orchestrator's memory of them.
After every merge, rebuild it from `.dev/tasks/`:

```bash
# Status of every result, and whether it has been merged
for f in .dev/tasks/step-*.result.md; do
  [ -f "$f" ] || continue
  m=unmerged; [ -f "$f.merged" ] && [ ! "$f" -nt "$f.merged" ] && m=merged
  printf '%s %s %s\n' "$f" "$(grep -m1 '^- Status:' "$f")" "$m"
done
ls .dev/tasks/step-*.md | grep -v '\.result\.md'   # briefs = launched steps
```

- Complete / Blocked / Failed: from the `Status:` lines.
- Running: a brief with no result.
- Ready next and Held: apply the launch rule
  (`references/parallelization.md` section 3) to those statuses.

If the rebuilt State disagrees with what you expected, trust the files and
log the difference in the `Decisions Log`.

## Resuming after an interruption

If a session starts and `.dev/orchestrator.md` already exists for the same
task (the Orchestrator crashed, the context was reset, or the Lead closed
the session), resume instead of starting over. This is the one time the
Orchestrator reads the whole scratchpad.

1. Read the whole scratchpad, then list `.dev/tasks/`.
2. Classify each step:
   - `.result.md` with a newer or equal `.merged` marker -> already merged;
     never relaunch a `Complete` step.
   - `.result.md` without a marker, or newer than it -> merge it now.
   - Brief but no result, runner `terminal` -> check whether its terminal
     is still alive (for tmux: `tmux list-windows -a | grep orch-s<N>-`).
     Alive -> keep waiting for it. Gone, or unknown -> ask the Lead.
   - Brief but no result, runner `inline` -> the agent died with the old
     session.
   - No brief -> not started; the launch rule decides.
3. A step that died mid-way left its partial edits in its worktree, not in
   the Lead's tree: follow `references/worktrees.md` section 9 (relaunch on
   top of them or drop the worktree, as the Lead chooses). A `Complete`
   result whose handoff has no `Integrated:` patch yet is integrated now
   (`references/worktrees.md` section 5). With worktrees off, the partial
   edits are in the owned files: show the Lead `git diff --stat` for them
   and ask whether to relaunch on top of them or have the Lead discard them
   first. Never discard anything yourself
   (`rules/critical-git-commits.md`).
4. Recompute `## State` (above), log the resume in the `Decisions Log`, and continue
   with the launch rule (`references/parallelization.md` section 3).
