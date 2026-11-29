# Plan intake, triage, planning, and execution-mode routing

## 1. Plan intake (always first)

Most of the time the Lead Developer hands the Orchestrator the plan. Look for
one, in this order:

1. the Lead's initial request (a numbered list, checklist, "Plan:" section,
   linked/attached plan file), then
2. the `## Plan` section of `.dev/orchestrator.md`.

If either contains a plan, it is the plan. The Orchestrator **never** creates,
rewrites, reorders, splits, merges, or regenerates it -- not even to "improve"
it, and not with a stronger model. See `rules/high-adopt-lead-plan.md`.

### Validating a Lead-provided plan

Validation checks the plan is executable as written; it does not edit it.

- Every step is concrete enough to hand to one Task Agent in a brief.
- Referenced files, services, commands and branches exist (quick read-only
  check, a Research Sub-agent may help).
- Dependencies between steps are clear enough to build the dependency map
  (`references/parallelization.md`).
- No step requires an undeclared destructive action or git mutation.

Outcomes:
- **Valid** -> record it verbatim in the scratchpad with
  `Source: Lead-provided`, then ask the mandatory pause question.
- **Gap found** -> `escalate_to_lead` with `reason: ambiguous_requirement`,
  naming the specific step and gap, with concrete options. Apply only the
  Lead's answer; log it in the `Decisions Log`.

## 2. Triage (only when no plan was provided)

Classify the task as **simple** if ALL hold:
- It touches a single file or a tightly-scoped single component.
- There is exactly one reasonable way to implement it.
- It does not touch shared/production configuration, credentials, or
  infrastructure.
- It does not require deleting or overwriting existing files/configs.

Otherwise it is **complex**. When in doubt, classify as complex.

A one-step plan (a simple task, or a Lead-provided plan with a single
step) has nothing to schedule: skip the dependency map and the mode
question, run it in single-session mode, and say so to the Lead ("one
step: running it here"). The Lead can still ask for a Task Agent.

A simple task becomes a one-step plan (`Source: Orchestrator, simple task`),
saved to `.dev/plans/` like any plan the Orchestrator creates (see "Saving
the plan" below).

## 3. Planning (complex task AND no plan provided)

Two options -- pick the one that fits, or offer both to the Lead:

- **Deploy the Planner Agent (default).** Spawn
  `dev-orchestrator:orch-planner` with the inline `Agent` tool and no
  `model` parameter. It runs on Opus with read-only tools (so it behaves as
  plan mode), uses graphify first when available, and returns a
  numbered plan with per-step `Writes`/`Reads`/`Needs`, hotspots, decisions
  for the Lead (each with 2-4 options, recommended first) and the choices
  it made itself. The Orchestrator never drafts the plan itself. In
  other harnesses, use the strongest configured model and note which one
  produced the plan (`references/models.md`).
- **Request the plan from the Lead** via `escalate_to_lead`
  (`reason: ambiguous_requirement`), e.g. when the task is too open-ended to
  plan responsibly.

The Orchestrator asks every decision with `AskUserQuestion`, then runs the
round table on the answered decisions (`references/round-table.md`). The
plan is a draft until the Lead approves it after the round table. Record
`Source: Planner-proposed (orch-planner, Opus), round table <run | skipped: reason>, approved by Lead on <date>`.
The Planner's `Writes`/`Reads`/`Needs` lines are a starting point for the
dependency map (`SKILL.md` step 5), still confirmed by research before scheduling.

Each plan step should be describable in one or two sentences, because that is
what one Task Agent receives.

### Saving the plan

Every plan the Orchestrator creates (a Planner draft or a one-step plan
for a simple task) is saved as its own file:

- Path: `.dev/plans/<task-id>.md`, where the task ID is
  `<YYYY-MM-DD>-<short-name>` (kebab-case, e.g. `2026-10-06-rate-limit`),
  relative to the project root. Create `.dev/plans/` if it does not exist.
  If the ID is taken by another task, add a suffix (`-2`) to the ID itself,
  so the plan file and `.dev/tasks/<task-id>/` keep the same name.
- When: as soon as the Planner Agent returns, before any other step. If the
  session is in plan mode (which cannot write files), write it as soon as
  plan mode exits; with Claude Code's plan approval, that is when the Lead
  approves it.
- Changes: if the Lead asks for changes, edit the same file and its
  `Status`/`Updated` lines; never create a second file for the same task.
- Lead-provided plans are not saved here: they already live where the Lead
  put them, and are recorded verbatim in the scratchpad.

```markdown
# Plan: <short task title>

- Source: <Planner-proposed (orch-planner, Opus) | Orchestrator, simple task>
- Status: <draft | in round table | approved by Lead on <YYYY-MM-DD> | superseded>
- Created: <YYYY-MM-DD HH:MM>
- Updated: <YYYY-MM-DD HH:MM>
- Scratchpad: .dev/orchestrator.md

## Task

<The Lead's task, verbatim.>

## Steps

1. <step, one or two sentences>
2. ...

## Lead decisions

- D1 <question the Orchestrator asked the Lead> -> <the Lead's answer>  (or "none")
- D1 after round table -> <kept | adopted: <path>>

## Round table

<Written by the Orchestrator after the panel (`references/round-table.md`
section 5), or "Skipped: <reason>".>
```

A saved plan never has an "Open questions" section, `TBD` or an unanswered
question: the Planner returns decisions with options, the Orchestrator asks
them in the main session (`SKILL.md` step 3), and only the answers land
here (`rules/critical-decisions-as-options.md`).

The scratchpad's `## Plan` section holds the same numbered steps plus a
`File: .dev/plans/<file>` line, so a resumed session can find it.

## Plan mode

Plan mode cannot write files, so nothing can be on disk until it exits.
In plan mode:

- Run intake, the Planner, the decisions (step 3) and the round table
  (step 4) as usual: every agent involved is read-only. Keep the state in
  the conversation instead of the scratchpad: Task-ID, phase, the
  decisions and their answers, the round-table brief (passed inline to the
  panelists, `references/round-table.md` section 7) and their replies.
- Do not check `.gitignore`, write `_decisions.md`, the round-table files,
  the plan file or the scratchpad yet.
- Present the final plan, with `## Lead decisions` and `## Round table`,
  through `ExitPlanMode`; the Lead's approval there is the plan approval.
- Right after plan mode exits, before anything else: record `Start` and
  `Dirty at start`, check `.gitignore`, then write the plan file, the
  scratchpad (`Phase: map`), `_decisions.md` and the round-table files,
  and continue with the dependency map.
- A Lead reply inside plan mode ("ok, option 2") continues the running
  workflow: never restart the Planner for it.
- **Compaction in plan mode restarts the planning.** All the state is in
  the conversation and nothing is on disk for the resume hook to find, so
  if the context is compacted before `ExitPlanMode`, start again from
  intake (the Lead's answers that survive in the summary can be offered
  as the recommended options, but ask them again).

## 4. Execution-mode routing

After intake/planning the Orchestrator always asks the mandatory question
(`SKILL.md` step 6), after showing the dependency map
(`references/parallelization.md`). Never infer the answer from the task's size.
The only exception is a request that already names the mode explicitly
("multi-agent, max 3"): then the Orchestrator shows the map, says it is
using that mode because the Lead said so, and starts without asking.

- **Single session** -> the Orchestrator executes each step in order itself,
  updating the scratchpad after each, then runs the final checks once. It
  starts each step from `.dev/tasks/<task-id>/research/` and may use read-only Research
  Sub-agents for anything that research does not answer
  (`references/agent-hierarchy.md`).
- **Multi-agent** -> dependency-driven: the Orchestrator launches every
  ready step (`references/parallelization.md` section 3), and for each one:
  1. writes the brief `.dev/tasks/<task-id>/step-[N]-[short-name].md`
     (template in `references/agent-hierarchy.md`), including the key
     findings from `.dev/tasks/<task-id>/research/step-[N]-[short-name].md`,
  2. starts the Task Agent on that brief: in a new terminal named
     `orch-s[N]-[short-name]` in the user's terminal app, or inline for a
     step marked `inline` (`references/terminal-launch.md`),
  3. waits in the background for the first new result among the running
     steps (`references/terminal-launch.md` section 5),
  4. merges that result into the scratchpad and launches whatever became
     ready. A `Blocked` or `Failed` step holds only its dependents.

  After the last step, the Orchestrator runs the final checks once (see
  below).

  The concurrency cap (default 4) and the map come from what the Lead saw
  at the mandatory pause; if the Lead asked for sequential, the cap is 1.

## 5. Final checks (once, at the end)

In either mode, after every plan step is complete, the Orchestrator runs the
project's fast checks once: lint, format check, typecheck, build/compile and
the project's own validators, discovered from the project's scripts or CI
config. It never runs test suites, and no check runs between steps. Results
go to the scratchpad's `## Final Checks` section.

When a check fails, the Orchestrator attributes it before reporting:

1. Extract the file paths from the failing output.
2. Match them against each step's owned files in the `## Dependency Map`.
3. Report to the Lead, in one message: each failing check, the step that
   owns each failing file (or "no owner" for files no step touched), and the
   relevant output.
4. Offer to relaunch only the owning step's Task Agent, with the same brief
   plus a `## Previous attempt` section (its result; its earlier work is
   already integrated, so it is part of the fresh worktree's base) and a
   `## Fix` section holding that step's errors. Its fix is integrated like
   any `Complete` step. It runs on the same
   runner as before and fixes only those errors in its owned files.
5. Only if the Lead agrees: relaunch, wait, merge, then rerun the checks
   once and report again. Never start another round on your own.

See `rules/high-checks-not-tests.md`.
