# Round table: four panelists review the decisions

After the Lead answers the plan's decisions and before the Lead approves
the plan, four read-only panelists debate every decision and say whether
it stays, with the reasons, or which other path to follow, why, and how
the evidence behind it. The Lead then reviews the outcome and approves.

## 1. When it runs

- **Runs** for every plan the Orchestrator created through the Planner
  Agent, once the Lead has answered all its decisions (`SKILL.md` step 3).
  It reviews the Lead's decisions (D#) and the Planner's own choices (C#).
- **Skipped** for one-step plans from simple tasks, for Lead-provided plans
  (`rules/high-adopt-lead-plan.md`: they are adopted as they are), when the
  plan has no D# and no C#, or when the Lead says so ("sin mesa redonda",
  "skip the round table"). Record the skip and its reason in the plan file.
- Runs **once** per plan. If the Lead adopts a path that changes the steps,
  the revised plan is not sent to the panel again unless the Lead asks.

## 2. The panel

Four `dev-orchestrator:orch-panelist` agents (Sonnet, read-only), spawned
with the inline `Agent` tool and **no** `model` parameter, each with one
lens:

| Seat | Lens | Looks at |
| --- | --- | --- |
| P1 | Architecture and maintainability | Fit with the codebase's patterns, coupling, contracts, how hard it is to change later |
| P2 | Security and risk | Attack surface, data integrity and loss, failure modes, reversibility, migration risk |
| P3 | Performance and operations | Latency, scale, resource and infra cost, deploy, observability |
| P4 | Pragmatism (challenger) | Simplicity, effort, delivery time, YAGNI; challenges every decision and looks for a simpler or cheaper path |

## 3. Brief file

Before round 1 the Orchestrator writes (in plan mode: keeps in the
conversation, section 7)
`.dev/tasks/<task-id>/round-table/brief.md` (create the directory), so
every panelist reads the same input and each `Agent` prompt stays short:

```markdown
# Round table brief -- <plan title>

ROOT: <absolute project root>
Plan: <absolute path of .dev/plans/<file>.md>

## Task
<the Lead's task, verbatim>

## Decisions
### D1: <title>
- Question: <question>
- Lead chose: <option>
- Not chosen: <the other options, with their trade-offs>
- Affects steps: <numbers>

## Planner choices
- C1: <choice> -- <the Planner's reason> (steps <numbers>)

## Evidence
<the Planner's Evidence lines>
```

## 4. Rounds

1. **Round 1 -- independent.** Launch the four panelists in a **single
   message** (four `Agent` calls, `run_in_background: false` is fine since
   the next step needs all four). Prompt: "Lens: <seat and lens>. Round 1.
   Round-table brief: <absolute path>. Project root: <ROOT>." Save each
   reply to `.dev/tasks/<task-id>/round-table/r1-p<N>.md`.
2. **Round 2 -- debate, only where they disagree.** An item is unanimous
   when all four say keep, or all four say change and propose the same
   path. For every non-unanimous item, launch the four again in one
   message, each with "Round 2", the brief path, and the paths of the other
   three round-1 files, limited to the disputed items. Save to
   `r2-p<N>.md`. If every item was unanimous, skip round 2.
3. Never run a third round. Disagreement left after round 2 goes to the
   Lead as it is.
4. **A panelist that fails.** If a panelist ends with an API error (for
   example a safeguards refusal), relaunch that seat once with the same
   prompt and `model: "opus"`. If it fails again, go on without it: mark
   the seat `no reply` in the synthesis and tell the Lead which seat is
   missing. Do not reword the lens or the task to get past a refusal.

## 5. Synthesis (the Orchestrator)

The Orchestrator does not vote and does not change any decision. Per item,
using the last round each panelist answered:

- **Keep**: at least 3 of 4 say keep (with a seat missing: all but one of
  the seats that replied, and at least two).
- **Change**: at least 3 of 4 say change (same rule with a seat missing). The proposed path is the one most
  of them converge on; if they propose different paths, list the top two.
- **Split**: anything else (2-2, or changes with no common path).

Write this section into the plan file, after `## Lead decisions`:

```markdown
## Round table

- Panel: P1 architecture, P2 security, P3 performance/ops, P4 pragmatism (orch-panelist, Sonnet)
- Rounds: <1 | 2 (on D#, C#)>
- Files: .dev/tasks/<task-id>/round-table/

### D1: <title> -- Lead chose: <option>
- Verdict: Keep (4/4) | Change (3/4) | Split (2/2)
- Why: <the panel's reasons the decision is good, or why it is not, merged into 2-5 lines>
- Proposed path: <Change/Split only>
  - Why this path: <2-4 lines>
  - Evidence: <path:line facts the panel cited, and what changed in round 2>
- Dissent: <seat: one line> | none
```

## 6. Lead review and approval

Show the Lead a short summary (one line per item: verdict and path), then
ask in **one** `AskUserQuestion` call:

- one question per **Change** item: "Adopt the panel's path" (first, with
  "(Recommended)") vs. "Keep my decision", plus the second path if there
  were two;
- one question per **Split** item: the Lead's original choice and the
  panel's path, with no recommendation;
- **Keep** items need no question.

Then:

1. Log every answer in the plan's `## Lead decisions` (marked
   `after round table`), in the scratchpad's `Decisions Log` and in
   `.dev/tasks/<task-id>/_decisions.md`.
2. If an adopted path changes steps, re-brief `orch-planner` with the
   current plan and the adopted paths, to revise **only** the affected
   steps (the Orchestrator never rewrites steps itself). Update the same
   plan file. If the revision returns **new** decisions (D# not seen
   before), ask them exactly like `SKILL.md` step 3, then run one round of
   the panel on those new items only (same seats, brief limited to them)
   and review them as in this section. Items already reviewed are not sent
   again.
3. Ask for approval of the plan as it now stands ("Approve the plan" /
   "Request changes"). Only an approved plan continues to the dependency
   map (`SKILL.md` step 5).

## 7. In plan mode

Plan mode cannot write files, but every agent here is read-only, so the
round table still runs. Keep the brief in the conversation and pass it
**inline** in each panelist's prompt (the full brief text instead of its
path); the panelists' replies stay in the conversation. The plan shown in
`ExitPlanMode` includes the `## Round table` section, and approving it
there is the Lead's approval. Right after plan mode exits, write the brief,
the replies, the plan file, the scratchpad and `_decisions.md`
(`references/execution-modes.md` -> "Plan mode").
