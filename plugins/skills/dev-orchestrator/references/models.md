# Model per role

The strongest model goes only where decisions and non-trivial code are
made; quick, factual work goes to the fastest one. Every pinned model uses
an alias (`opus`, `sonnet`, `haiku`), so the skill always follows the
latest release of each family without editing it (in November 2026:
Opus 5.5, Sonnet 5.5, Haiku 5.5).

| Role | Model | Why | How it is set |
| --- | --- | --- | --- |
| Orchestrator (Level 0) | `opus` | Triage, synthesis of the round table, integration, and the steps themselves in single-session mode | `claude --model opus` or `/model opus` |
| Planner Agent | `opus` | The plan and its decisions drive everything after | `orch-planner` definition |
| Round-table panelists (x4) | `sonnet` | Four parallel reviews from one lens each; the diversity comes from the lenses, the synthesis from Opus | `orch-panelist` definition |
| Task Agent, terminal step | `opus` | Non-trivial code across several files | `--model opus` in the launch command |
| Task Agent, inline step | `sonnet` | Small steps: at most 2 known files, no hotspot | `model: "sonnet"` on the `Agent` call |
| Research Sub-agent | `sonnet` | Questions that need understanding code: footprints, impact, risks | `orch-researcher` definition |
| Scout | `haiku` | Narrow facts: where is X, who calls Y, files of a small step, check commands | `orch-scout` definition |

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
  parameter: a per-call `model` overrides the definition.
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
