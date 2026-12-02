# Context Scratchpad format

## Purpose

In multi-agent mode, Task Agents must not receive the full chat history --
only their own step's instructions plus the project state they need. The
Context Scratchpad is that state: a single tracked file the Orchestrator reads
before every step and updates after every step, instead of relying on
conversation memory.

## Location and ownership

- `.dev/orchestrator.md`, relative to the project root, is the scratchpad
  of the **active** task only. Create `.dev/` if it does not exist. Plain
  markdown, so the Lead can read it at any time.
- Every task has an ID, `Task-ID: <YYYY-MM-DD>-<short-name>` (the plan
  file's name when the Orchestrator created the plan; built the same way
  for a Lead-provided plan; `-2` on a clash). Everything that belongs to
  the task lives in its own folder, `TASK_DIR="$ROOT/.dev/tasks/<task-id>"`,
  so a second task in the same project never sees the first one's briefs,
  results, `.merged` markers, research or decisions. `TASK_DIR` is
  **always absolute** (built from `ROOT`), in every command and every
  brief: Task Agents run in worktrees that have no `.dev/`, so a relative
  `.dev/...` path would make them miss their brief and write their result
  where the Orchestrator never looks.
- Plans the Orchestrator creates are saved in `.dev/plans/<task-id>.md`
  (`references/execution-modes.md` -> "Saving the plan").
- Task Agent worktrees live outside the project in
  `<parent>/.<project>-orch/` (`references/worktrees.md`), never in `.dev/`.
- `<TASK_DIR>/research/` holds the footprint research, one file per step,
  written by the Orchestrator from its readers' replies. Each file starts
  with `Taken after: <steps Complete at that time, or "no step had run">`
  and is rewritten with a new header when refreshed.
- `<TASK_DIR>/round-table/` holds the round-table brief and the
  panelists' replies (`references/round-table.md`).
- `<TASK_DIR>/_decisions.md` mirrors the `Decisions Log`. It is **created
  the first time a decision is logged, if missing, and only appended to
  after that**: never recreate or truncate it. It is the only shared file
  Task Agents read.
- `.dev/` holds the Lead's task, decisions and agent notes, so it must not
  end up in commits. If `.dev/` is not in `.gitignore`, ask the Lead to add
  it (or confirm they want it tracked) before the first write.
- **Only the Orchestrator writes the scratchpad.** Each Task Agent writes
  its own `<TASK_DIR>/step-[N]-[short-name].result.md`; the Orchestrator
  merges it into `Task Agent Handoffs`. Readers (researchers, scouts,
  panelists, the Planner) never write anything.

```
<project root>/
  .dev/
    orchestrator.md                   # active task's scratchpad (Orchestrator writes)
    plans/
      <task-id>.md                    # plans the Orchestrator creates
    tasks/
      <task-id>/                      # TASK_DIR: one folder per task
        orchestrator.md               # the scratchpad, moved here when the task is done
        _rules.md                     # Task Agent rules, copied once per task
        _decisions.md                 # Lead decisions, append-only (Task Agents read)
        step-1-<short-name>.md        # brief (Orchestrator writes)
        step-1-<short-name>.result.md # result (Task Agent writes)
        step-1-<short-name>.patch     # what the step changed (Orchestrator writes)
        research/
          step-1-<short-name>.md      # footprint research (Orchestrator writes)
        round-table/
          brief.md, r1-p1.md, ...     # round table (Orchestrator writes)
```

## Task identity: resume or new task

At intake, before anything else:

1. No `.dev/orchestrator.md` -> new task.
2. It exists with `Phase: done` -> archive it (step 4 below) and start a
   new task.
3. It exists with any other `Phase` -> compare its `## Task` and `Task-ID`
   with the Lead's request. Clearly the same task (the Lead says "continue",
   "sigue", names the task, or the request is a reply inside it) -> resume
   ("Resuming after an interruption"). Anything else -> ask with
   `AskUserQuestion`: "Resume <task-id> (phase <phase>)" / "Archive
   <task-id> as unfinished and start the new task". Never guess.
4. Archiving: move `.dev/orchestrator.md` to `.dev/tasks/<task-id>/orchestrator.md`
   (append `- Archived: <date> (<done | unfinished>)` to its `## State`).
   Nothing else moves: the rest already lives in that task's folder.

## Format

```markdown
# Orchestrator Scratchpad

## State

<At most ~15 lines. The only section read before every launch. Recomputed
after every result from the files in .dev/tasks/<task-id>/, never edited from memory
(see "Recomputing State" below).>
- Task-ID: <YYYY-MM-DD>-<short-name>
- Phase: <intake | decisions | round-table | awaiting-approval | map | executing | final-checks | done>
- Mode: <single session | multi-agent, cap N | not chosen yet>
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
File: <.dev/plans/<task-id>.md, for plans the Orchestrator created | none (Lead-provided)>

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
- Start: <`git rev-parse HEAD` at intake, before any write>
- Dirty at start: <`git status --porcelain` at intake, outside .dev/, or "clean">
- Git identity: <user.name / user.email, checked at the mandatory pause>
- Task Agent permissions: <auto | acceptEdits (auto not available) | other mode the Lead chose> + read-only allowlist ($WTROOT/_settings-s<N>.json)

## Decisions Log

<Append-only. One entry per Lead decision:>
- <YYYY-MM-DD HH:MM> -- <what was asked> -> <what the Lead decided>

## Task Agent Handoffs

<One subsection per step, in the form:>

### Step <N>: <short step title>
- Runner: <terminal orch-s<N>-<short-name> | inline>
- Brief: .dev/tasks/<task-id>/step-<N>-<short-name>.md
- Research: .dev/tasks/<task-id>/research/step-<N>-<short-name>.md
- Owned files: <paths>
- Worktree: <path> (base <snapshot sha>) | removed | none (worktrees off)
- Integrated: <.dev/tasks/<task-id>/step-<N>-<short-name>.patch | not yet | rejected: <ownership | apply check>: <paths>>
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
- Update `Phase` in `## State` the moment the workflow moves to the next
  phase, so a resume knows where it stopped even before any step ran.
- **After** every result: merge it, append to `Decisions Log` if a Lead
  decision was involved, touch the result's `.merged` marker, and rewrite
  `## State`.
- Never delete history from `Decisions Log` or `Task Agent Handoffs` -- both
  are append-only, so the Lead can always reconstruct how the project got to
  its current state.

## Recomputing State

`## State` must match the files, not the Orchestrator's memory of them.
After every merge, rebuild it from `.dev/tasks/<task-id>/`:

```bash
# Status of every result, and whether it has been merged
for f in "$TASK_DIR"/step-*.result.md; do
  [ -f "$f" ] || continue
  m=unmerged; [ -f "$f.merged" ] && [ ! "$f" -nt "$f.merged" ] && m=merged
  printf '%s %s %s\n' "$f" "$(grep -m1 '^- Status:' "$f")" "$m"
done
ls "$TASK_DIR"/step-*.md | grep -v '\.result\.md'   # briefs = launched steps
```

- Complete / Blocked / Failed: from the `Status:` lines.
- Running: a brief with no result.
- Ready next and Held: apply the launch rule
  (`references/parallelization.md` section 3) to those statuses.

If the rebuilt State disagrees with what you expected, trust the files and
log the difference in the `Decisions Log`.

## Resuming after an interruption

When "Task identity" above says resume (the Orchestrator crashed, the
context was compacted or reset, or the Lead closed the session), continue
from the recorded `Phase` instead of starting over. This is the one time
the Orchestrator reads the whole scratchpad.

0. By `Phase`:
   - `intake`, `decisions` -> re-ask the decisions not yet in the plan's
     `## Lead decisions` (the plan file holds the Planner's draft).
   - `round-table` -> reuse the `round-table/` replies already on disk and
     run only the missing seats or round.
   - `awaiting-approval` -> show the `## Round table` again and ask for
     approval.
   - `map` -> redo the research that has no file in `research/`, then the
     mandatory pause.
   - `executing` -> steps 1-4 below. `final-checks` -> run the checks.
1. Read the whole scratchpad, then list `<TASK_DIR>/`.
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
