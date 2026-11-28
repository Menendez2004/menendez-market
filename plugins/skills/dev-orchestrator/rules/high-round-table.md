---
title: Run the round table after the decisions and before plan approval
impact: HIGH
tags: [planning, review, multi-agent, decisions]
---

**Incorrect:** the Lead answers the decisions and the Orchestrator goes
straight to the dependency map; or it runs the panel but rewrites the
decisions with the panel's view; or it reports "the panel agreed" without
the reasons and the evidence.

**Correct:** four `orch-panelist` agents (architecture, security,
performance/ops, pragmatism) review every D# and C# in parallel, debate a
second round only where they disagree, and the Orchestrator writes the
`## Round table` section: verdict, why, and for every change the path, why
and how the panel got there. The Lead chooses per item with
`AskUserQuestion` and approves the plan. Procedure: `references/round-table.md`.

**Why it matters:** a decision made in one click benefits from an
independent check from several angles before code depends on it, but the
check must stay advice: the Lead still decides and approves.
