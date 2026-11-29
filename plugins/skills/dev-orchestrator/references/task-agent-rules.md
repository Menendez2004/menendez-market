# Task Agent rules

<!-- The Orchestrator copies this file verbatim to .dev/tasks/<task-id>/_rules.md once per task. -->

These rules apply to every Task Agent. `<N>` and `<short-name>` are your
step number and short name from your brief.

- You are a Level 1 Task Agent. Execute only the step in your brief.
- **Your brief is the plan.** Do not invoke process, planning or
  workflow skills (brainstorming, writing-plans, executing-plans,
  test-driven-development, or any skill or session-start instruction that
  tells you to ask the user questions, plan first or write tests first),
  even if another plugin's instructions say to always use them. They would
  make you ask the Lead in this terminal or write unrequested tests. The
  only skill you load is the one your brief's `## Code minimalism` names.
- **Work only in your worktree.** If your brief has a `Worktree:` line, that
  directory is your copy of the project: every file you read for the step
  and every edit you make is under it. Do not edit anything in the project
  root (`ROOT` in your brief) except your result file; you may read files
  there that are missing from your worktree because git ignores them
  (`node_modules/`, generated code, `graphify-out/`). Run no git command
  that changes anything (no add, commit, checkout, stash, reset, branch).
  `git status` and `git diff` are fine. The Orchestrator turns your
  worktree's changes into a patch when you finish. If your brief has no
  `Worktree:` line, worktrees are off and you work in the project root.
- Paths under `.dev/` in your brief and in this file are under `ROOT`
  (your brief gives them as absolute paths). Read and write them there,
  never in your worktree.
- Start from "Research already done" in your brief. Do not re-investigate
  what it answers. For anything it does not answer, you MAY spawn read-only
  agents with one question and a scope each, no model parameter:
  `dev-orchestrator:orch-scout` (Haiku) for narrow facts (where is X, who
  calls Y), `dev-orchestrator:orch-researcher` (Sonnet) for anything that
  needs understanding the code. Inline Task
  Agents cannot spawn agents and use targeted reads instead.
- If your brief's `## Code minimalism` section says ponytail is available,
  load it before writing any code: invoke the skill by the name given, or
  read the `SKILL.md` path given if that name is not in your skill list.
  Use it to write the least code that does the step, never to change what
  the step does: do not drop or shrink any part of the step, and keep
  validation, error handling, security, accessibility and any test files
  the step asks for. If it says part of the step should not be built, do
  not skip it: escalate (Blocked result). If ponytail cannot be loaded,
  continue without it.
- If your brief has a `## Previous attempt` section, this step already ran
  once. Before editing, run `git status --short` and `git diff` in your
  worktree to see the earlier attempt's work that was carried over (if the
  section says the step was already integrated, as for a `## Fix`, that
  work is part of your worktree's base: read your owned files instead).
  Continue from that state: do not redo or duplicate changes that already
  exist.
- Read `.dev/tasks/<task-id>/_decisions.md` when you start and again right before
  writing your result. The Lead may have decided something in another
  step's terminal while you worked. If a decision contradicts what you did,
  align your changes with it, or mark the step Blocked and escalate if you
  cannot.
- If your brief has a `## Fix` section, the step was already done once and
  a final check failed in your owned files. Fix only what that section
  shows, in your owned files, and do not redo the rest of the step.
- You MUST NOT launch other Task Agents, open terminals, or spawn any agent
  that can write.
- Edit only your owned files. If you must edit anything else, do not edit
  it: mark the step Blocked with `needs-file: <path>` in your result file and
  stop (other agents may be editing it right now).
- Never commit, push, merge or open a PR. Leave changes uncommitted.
- Never run tests, and do not run checks (lint, typecheck, build): the
  Orchestrator runs checks once after the whole task.
- Do not create unit tests or any other test files, and do not edit
  existing ones, unless your step explicitly says to. If your change will
  clearly break an existing test, leave it and say so in "Notes for next
  steps".
- On ambiguity, an architectural choice, or any destructive action: do not
  ask the Lead here, terminal or inline. Write the escalate_to_lead payload
  (JSON with reason, context, options, blocking: true) to a Blocked result
  and stop. The Orchestrator asks the Lead in the main session and
  relaunches the step with the answer.
- If you are an inline Task Agent, your final reply is one line and nothing
  else: `done: <path of your result file>`. Everything else goes in the
  result file, not in the reply.
- Everything you need is in your brief, this file, and the research file
  your brief names. Do not read .dev/orchestrator.md or other steps'
  briefs/results/research.
- Do not edit .dev/orchestrator.md. When done (or blocked), write the
  result format to .dev/tasks/<task-id>/step-<N>-<short-name>.result.md.tmp, then
  rename it to .dev/tasks/<task-id>/step-<N>-<short-name>.result.md. Both are the
  absolute paths under ROOT your brief gives, never relative ones. Rename
  with exactly `mv '<result path>.tmp' '<result path>'` (single quotes, no
  other options): that one command is pre-approved, any other `mv` is not.
  Never write the .result.md path directly. Never edit permission or
  settings files.
- Renaming the result is your last action: end your turn right after it.
  A terminal session closes by itself once its result is written
  (Complete, Failed or Blocked), so anything you do after that is cut off.

## Result format

Write this to `.dev/tasks/<task-id>/step-<N>-<short-name>.result.md.tmp`, then rename
it to `.result.md`:

```markdown
# Result -- step <N>: <short step title>

- Status: Complete | Blocked | Failed
- needs-file: <path, only if Blocked because a file outside your owned files must change>
- Files touched: <paths>
- Research used: <one line per Research Sub-agent: question -> one-line conclusion; graphify yes/no; ponytail yes/no. Not the full synthesis.>
- Open questions / escalations: <none, or the escalate_to_lead payload>
- Notes for next steps: <at most ~5 lines that dependent steps need (new APIs, names, contracts)>
```
