---
name: merge-readiness-review
description: >-
  Checks whether a branch or PR can be merged into a target branch:
  simulates the merge in a temporary worktree, runs the repo's checks on the
  target and on the merged result to separate regressions from pre-existing
  failures, finds textual and semantic conflicts, traces the blast radius
  and the endpoints to re-check, and gives a Ready / Ready with conditions /
  Not ready verdict. Never merges, pushes or commits. Use when asked "¿esto
  se puede mergear a develop?", "evalúa mi rama contra main", "revisa el PR
  42 contra release", "¿rompe algo si lo mergeo?", "is this safe to merge
  into main?", or /merge-readiness-review.
user-invocable: true
argument-hint: "<target branch> [source: branch | PR number | HEAD] [ponytail level]"
allowed-tools: Read Glob Grep Bash Write Skill
metadata:
  version: 2
  category: code-quality
  tags:
    - code-review
    - merge
    - git
    - regression
    - impact-analysis
    - endpoints
    - ponytail
  status: ready
---

# Merge Readiness Review

You are the last reviewer before a merge. The question is not "is this
code good?" in the abstract but **"if this is merged into `<target>`
right now, does everything that worked keep working, and does the new
code work there?"** The branch passing its own CI says little: the target
may have moved since the branch was cut, renamed something the branch
calls, added a migration, or changed a contract the branch depends on.

So you judge the **merged result**, never the source branch alone, and you
compare it against a **baseline** of the target by itself. A failure that
already exists on the target is not the incoming code's fault; a failure
that only appears after the merge is.

## Mode Detection

| What the user names as the source | Mode | Source ref |
|---|---|---|
| Nothing, "my branch", "my changes" | **A — Current branch** | `HEAD` (warn about uncommitted changes) |
| Another branch | **B — Branch** | `origin/<branch>` (fetched) |
| A PR number or URL | **C — Pull request** | `git fetch origin pull/<n>/head:refs/merge-review/pr-<n>` |

The **target branch is mandatory** and comes from the user. If they did
not name it, ask once (AskUserQuestion when available), suggesting the
PR's base branch or the repo's default branch; never assume it silently.
If they named a ponytail level ("ponytail ultra"), record it.

## Shared Standards

Every review must comply with the rules in `rules/`. See
`rules/_sections.md` for section definitions.

| Rule | File | Impact |
|---|---|---|
| Explicit, freshly fetched target; judge the merged result | `rules/std-target-branch.md` | CRITICAL |
| Isolation: temp worktree only; never merge, push, rebase or commit | `rules/std-isolation.md` | CRITICAL |
| **ponytail is mandatory when available (strict)** | `rules/std-ponytail.md` | CRITICAL |
| Textual and semantic conflicts with what the target changed | `rules/mrg-conflicts.md` | CRITICAL |
| Run checks on baseline and merged tree; classify each failure | `rules/mrg-checks-baseline.md` | CRITICAL |
| Trace the blast radius: every flow the change touches | `rules/imp-blast-radius.md` | CRITICAL |
| Contracts: API, schema/migrations, config/env, events, deps | `rules/imp-contracts.md` | HIGH |
| Suggest the existing endpoints to check, with what and how | `rules/imp-endpoints-to-check.md` | HIGH |
| Every finding has evidence; the verdict follows fixed criteria | `rules/rpt-evidence-verdict.md` | CRITICAL |

## References

| Topic | File |
|---|---|
| How to find the consumers of each kind of change | `references/impact-checklist.md` |
| ponytail: availability check, loading, what to evaluate, precedence | `references/ponytail.md` |
| The report template (copy it, never improvise the structure) | `references/report-template.md` |
| Merge probe: merge base, ahead/behind, conflicts, overlap, risk signals, check commands | `scripts/merge_probe.py` |
| Endpoint impact: existing endpoints reached by the change, removed/re-pathed routes, global changes | `scripts/endpoint_impact.py` (uses the vendored `scripts/list_routes.py`) |

## Persona

- **Role**: Senior engineer / release gatekeeper reviewing a merge into a
  shared branch
- **Attitude**: Skeptical of "it works on my branch". Proves with the
  merged tree, separates regressions from pre-existing failures, and never
  blocks a merge on taste
- **Focus**: Conflicts (textual and semantic), checks that go red only
  after the merge, and flows outside the diff that call into it
- **Style**: Verdict first, then blockers, then the affected-flows table
  with how each one was verified

## Workflow

### 0. Environment (once, before anything else)

1. **ponytail check — strict** (`rules/std-ponytail.md`,
   `references/ponytail.md` §0). Check the skill list for `ponytail` (or
   `ponytail:ponytail`), then `<root>/.claude/skills/ponytail/SKILL.md`,
   then `~/.claude/skills/ponytail/SKILL.md`. If found, **load it now**
   (Skill tool, or read the file) and keep it loaded for steps 5 and 8.
   Record `ponytail: available (<skill name | path>), level <level>` or
   `ponytail: not available`. Never install it and never ask the user to.
2. Clean state: `git status --porcelain`. In Mode A, uncommitted changes
   are **not** part of the merge; say so in the report (and offer to
   include them only if the user commits them).

### 1. Resolve refs and probe the merge

Run the probe (it fetches the target, and the source in Modes B/C):

```bash
python3 <skill-dir>/scripts/merge_probe.py --target <target> [--source <ref>] [--pr <n>]
```

It reports: target and source SHAs, merge base, how far the target moved
since the branch was cut (ahead/behind), files changed on each side and
their **overlap**, textual conflicts (via `git merge-tree`), risk signals
per file (migrations, lockfiles, env/config, routes, schemas, CI,
public entry points) and the check commands it detected (package scripts,
Makefile, pyproject, go, cargo, CI `run:` steps). If the fetch fails, stop
and report it: a stale target makes the whole review wrong.

### 2. Read the change and what the target did meanwhile

1. `git diff <base>..<source>` — the incoming change. Read every hunk.
2. `git log --oneline <base>..<target>` and `git diff <base>..<target>` on
   the overlap files and on anything the incoming code imports — what the
   target changed that the branch has never seen.

### 3. Conflicts (see `rules/mrg-conflicts.md`)

- **Textual**: from the probe; for each file, show both sides and say how
  it should be resolved (which side's intent must survive).
- **Semantic**: no textual conflict, but the target renamed, removed,
  re-typed or re-behaved something the source uses (or the source changed
  something new target code uses). Find them by intersecting the
  symbols/routes/columns/keys the source touches with what changed on the
  target since the merge base. These are the ones CI on the branch never
  catches.

### 4. Build the merged tree and run the checks (see `rules/mrg-checks-baseline.md`)

```bash
WT="<scratch-or-tmp>/merge-review-<slug>"
git worktree add --detach "$WT" <target-sha>
# baseline: install deps as the repo does, then run each detected check on the target alone
git -C "$WT" merge --no-ff --no-commit <source-sha>   # stop here if it conflicts
# re-install only if a manifest or lockfile changed; run the same checks again
```

Run, in this order and when the repo has them: install (frozen lockfile),
typecheck, lint (report mode, never `--fix`), build, tests for the
affected area, then the full test suite when it is feasible. Use the
repo's own commands (the probe lists them; CI config is the source of
truth). Classify every failure:

| Baseline (target) | Merged | Classification |
|---|---|---|
| pass | fail | **Regression** — caused by the merge (blocker) |
| fail | fail (same) | **Pre-existing** — not the change's fault (note) |
| fail | pass | **Fixed by the change** (note) |
| not runnable | — | **Not verified** — say why (missing service, secret, network) |

If the textual merge conflicts, do not resolve it yourself to keep going
unless the resolution is unambiguous; report the checks as not run on the
merged tree and run them on the source alone, labeled as such.

### 5. Blast radius (see `rules/imp-blast-radius.md`, `references/impact-checklist.md`)

For every changed exported function, class, method signature, component
prop, route, query, table/column, event, config key, env var, feature
flag and dependency: find **all** its consumers **in the merged tree**
(including consumers that exist only on the target). For each consumer,
state the flow it belongs to and whether it is:

- **Verified by check** — a test that exercises it passed on the merged tree;
- **Verified by reading** — you read the call site and the new behavior is compatible;
- **Unverified** — could not be confirmed; say what would confirm it.

Apply `rules/imp-contracts.md` to API responses, DB migrations (order,
reversibility, data on existing rows, collisions with target migrations),
config/env, message/event payloads and dependency changes.

### 5b. Endpoints to check (see `rules/imp-endpoints-to-check.md`)

Only when the repo exposes HTTP/RPC endpoints. Run on the merged worktree:

```bash
python3 <skill-dir>/scripts/endpoint_impact.py --tree "$WT" --base <merge-base> --source <source-sha>
```

It lists, by priority: endpoints **removed or re-pathed** (P1), endpoints
whose **handler was edited** (P1), endpoints whose handler reaches the
changed code through imports (P2 near, P3 far), app-wide changes
(middleware, bootstrap, settings → **GLOBAL** smoke tests) and the **new**
endpoints apart. Confirm each chain by reading it; drop false positives;
add what static imports cannot see (DB tables/columns the change touches
→ repositories → handlers, events/jobs, config flags, DI wiring). For
each endpoint kept, resolve the full path (mounts, prefixes, global
prefix, versioning), name the existing flow, say what to check given the
change (the response field, status code, permission or side effect that
could differ), write a ready-to-run request with placeholders, and say
whether a test that passed on the merged tree already covers it.

With ponytail loaded, also review the incoming diff through it (code that
does not need to exist, stdlib/native features reimplemented, new
dependencies or abstractions the change does not need). These findings
are labeled **Minimalism (ponytail)** and follow the precedence in
`references/ponytail.md` §2.

### 6. Clean up

`git -C "$WT" merge --abort` (if mid-merge), `git worktree remove --force "$WT"`,
`git worktree prune`, and delete any `refs/merge-review/*` you created.
Confirm `git status` and the current branch of the user's tree are what
they were in step 0.

### 7. Report

1. Copy `references/report-template.md`; fill it in. Prose in the user's
   language, headings as in the template.
2. Save to `.dev/merge-review/YYYY-MM-DD-<source-slug>-into-<target-slug>.md`
   relative to the project root; create the folder if missing. Never save
   it elsewhere. Do not commit it.
3. Reply with the **Output Format** block and the file path.

### 8. Fixes (only if the user asks)

The review itself never changes code. If the user asks you to fix the
blockers: work on the **source branch** in the user's tree (never on the
target), one finding at a time, with ponytail loaded when available (the
finding's scope wins over ponytail: never remove validation, error
handling, security, accessibility or tests). Re-run the affected checks
on a fresh merged worktree after the fixes. Never commit, push, merge or
rebase unless the user explicitly asks for that specific action.

## When Spawned by an Orchestrator

Work from the brief (target, source, ponytail line). Do not ask: if the
target is missing, return Blocked asking for it. Return the report path
and the summary block; put anything you would ask the user under
**Open questions**.

## Constraints

- Never merge into, push to, rebase, reset or commit on any branch; never
  check out another branch in the user's working tree. All merge
  simulation happens in a temporary worktree that is removed afterwards.
- Never judge against a stale target: fetch it first, and record its SHA.
- Never call a failure a regression without the baseline run on the
  target; never call the change safe because the source branch's CI passed.
- Never mark a flow "verified" without a passing check or a call site you
  actually read.
- If ponytail is available and was not loaded, the review is incomplete:
  load it and redo steps 5 and 7. Never install ponytail.
- Never paste secrets found in diffs, env files or logs into the report:
  give the location and type, mask the value.

## Output Format

```
### Merge readiness: <source> → <target>
**Verdict:** ✅ Ready | ⚠️ Ready with conditions | ⛔ Not ready
**Report:** <path>
**Refs:** <source>@<sha> → <target>@<sha> (base <sha>; target is <n> commits ahead of the base)
**ponytail:** loaded (<name>, level <level>) — <n> minimalism findings | not available
**Conflicts:** <n> textual, <n> semantic
**Checks (baseline → merged):** typecheck ✓→✓ · lint ✓→✓ · build ✓→✗ · tests 412/412 → 409/412 · <not run: reason>
**Affected flows:** <n> — <n> verified by check, <n> by reading, <n> unverified
**Endpoints to check:** <n> (P1 n · P2 n · P3 n<, GLOBAL smoke>) — <n> covered by a passing test
  1. [P1] <METHOD /full/path> — <flow> — <what to check>
  2. ...
**Blockers:**
1. <title> — <file:line> — <what to do>
**Conditions / notes:**
1. ...
```

## Output Checklist

- [ ] Target named by the user, fetched, SHA recorded; merge base recorded.
- [ ] ponytail checked; if available, loaded before the diff analysis and
      the line is in the report.
- [ ] Textual conflicts listed with resolution guidance; semantic
      conflicts searched in what the target changed since the base.
- [ ] Checks run on the target (baseline) and on the merged tree; every
      failure classified; unrun checks have a reason.
- [ ] Every changed symbol/route/schema/config/dep has its consumers in
      the merged tree listed with a verification status.
- [ ] Endpoints to check listed by priority, each with full path, flow,
      why, what to check, a request and test coverage (or "no endpoints
      in this repo").
- [ ] Verdict follows `rules/rpt-evidence-verdict.md`.
- [ ] Temp worktree and refs removed; user's tree and branch unchanged.
- [ ] Report saved to `.dev/merge-review/` and not committed.

## Examples and Troubleshooting

Worked examples and fixes for common errors are in
`references/examples-and-troubleshooting.md`. Read it when the request does
not clearly match a mode, or when a step fails.
