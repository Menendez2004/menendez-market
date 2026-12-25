# Model per role

The strongest model goes only where decisions and non-trivial code are
made; quick, factual work goes to the fastest one. Every pinned model uses
an alias (`opus`, `sonnet`, `haiku`), so the skill always follows the
latest release of each family without editing it (in December 2026:
Opus 5.6, Sonnet 5.6, Haiku 5.5).

Current models default to `medium` effort, and a subagent on a model other
than the session's does not inherit the session's `/effort`. So every role
sets its own effort: high where the plan and the code are decided, low for
quick facts.

| Role | Model | Effort | Why | How it is set |
| --- | --- | --- | --- | --- |
| Orchestrator (Level 0) | `opus` | `high` (`/effort high`) | Triage, synthesis of the round table, integration, and the steps themselves in single-session mode | `claude --model opus` or `/model opus` |
| Planner Agent | `opus` | `high` | The plan and its decisions drive everything after | `orch-planner` definition |
| Round-table panelists (x4) | `sonnet` | `medium` | Four parallel reviews from one lens each; the diversity comes from the lenses, the synthesis from Opus | `orch-panelist` definition |
| Task Agent, terminal step | `opus` | `high` | Non-trivial code across several files | `--model opus --effort high` in the launch command |
| Task Agent, inline step | `sonnet` | `medium` (default) | Small steps: at most 2 known files, no hotspot | `model: "sonnet"` on the `Agent` call |
| Research Sub-agent | `sonnet` | `medium`, `maxTurns: 30` | Questions that need understanding code: footprints, impact, risks | `orch-researcher` definition |
| Scout | `haiku` | `low`, `maxTurns: 8`, no CLAUDE.md | Narrow facts: where is X, who calls Y, files of a small step, check commands | `orch-scout` definition |

## Which reader to use

- **Scout (`orch-scout`, Haiku)** when the answer is a fact you could find
  with a couple of searches: a symbol's location, its callers, the files a
  small step touches, the project's lint/build commands. If it replies
  `needs-researcher`, ask a Research Sub-agent instead.
- **Research Sub-agent (`orch-researcher`, Sonnet)** when the answer needs
  understanding: how a flow works, what a change breaks, a step's footprint
  when it may touch a hotspot or more than 2 files.
- Never use either for design choices: those are decisions for the Lead.

## Spawning rules

- Spawn the plugin agents (`dev-orchestrator:orch-planner`,
  `orch-panelist`, `orch-researcher`, `orch-scout`) with **no** `model`
  or `effort` parameter: a per-call value overrides the definition.
- A researcher or scout that hits its `maxTurns` returns a partial answer:
  narrow the question and ask again instead of widening the brief.
- Only when the Lead asks for the strongest model on a very complex plan,
  spawn `orch-planner` with `model: "fable"` (Fable: hardest reasoning and
  long-horizon work, about twice Opus' price). Never by default, and note
  it in the scratchpad's `## Environment`.
- Do not run the Orchestrator on `opusplan`: outside plan mode it falls back
  to Sonnet, and the Orchestrator executes steps in single-session mode. If
  the session is not on Opus when execution starts, ask the Lead once to
  switch (`/model opus`).
- Fallbacks when the plugin agents are missing (the skill was copied
  without the plugin), noted in the scratchpad's `## Environment`:
  planner -> `Plan` with `model: "opus"`; panelists and researcher ->
  `Explore` with `model: "sonnet"` and the full instructions in the
  prompt; scout -> `Explore` with `model: "haiku"`.
- Other harnesses that cannot pick a model per role: use the strongest
  configured model for planning and the round table, and record which
  models actually ran.
