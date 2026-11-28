---
title: Every open point is a decision with options, never an open question
impact: CRITICAL
tags: [escalation, hitl, planning, decisions]
---

**Incorrect:**

```markdown
## Open questions for the Lead
- Which cache should we use?
- What rate limit do we want? TBD
```

Saved in `.dev/plans/<file>.md` or pasted in chat as a list. The Lead has to
read, think up the alternatives and type answers; the plan file is not
executable while it holds them.

**Correct:**

The Planner returns each point as a decision (D#) with 2-4 concrete options,
the recommended one first with its trade-off. The Orchestrator asks all of
them in one `AskUserQuestion` call, exactly like any other escalation, and
only the answers reach the plan file under `## Lead decisions`. A missing
value is offered as plausible values ("100 req/min (Recommended)",
"1000 req/min"); the Lead can still type another through "Other".

**Check before saving or showing a plan:** the file contains no
`Open questions`, `TBD`, `TODO` or unanswered question. If the Planner
returned a bare question, turn it into options only by re-briefing the
Planner, never by inventing them yourself.

**Why it matters:** decisions with options are answered in one click, keep
the human in control without the cost of composing answers, and make the
plan file a record of what was decided, not of what is still pending.
