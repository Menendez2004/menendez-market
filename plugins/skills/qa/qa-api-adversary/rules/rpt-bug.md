---
title: Report bugs to the configured issue tracker
impact: HIGH
tags:
  - qa
  - bug-reporting
  - issue-tracker
  - linear
  - github
---

## Rule

When you find a bug, report it inline in the test output, redacted per `rules/sec-secrets.md`. Then file it in the configured issue tracker, except for security bugs, which follow **Security findings** below. Read `.qa/config.yml` to find the provider. If no issue tracker is configured, put every bug's details in the final output for the orchestrator to collect.

**Incorrect (bug reporting):**

```
### Test: SQL injection in name field
**Result:** BUG
**Notes:** Got a 500 error
```

- Error: The report lacks the exact input, the response, and the severity, and the bug was not filed.
- Cause: Agent reported a vague failure without following the structured bug reporting format.

**Correct (bug reporting):**

```
### Test: SQL injection in name field
**Intent:** Test input validation against SQL injection
**Input:** POST /api/users — Authorization: <redacted:QA_AUTH_TOKEN> — {"name": "' OR '1'='1"}
**Response:** 500 — {"error": "PSQLException: syntax error at or near \"1\" …[truncated 1840 bytes]"}
**State after:** Users table intact (checked via GET /api/users)
**Result:** BUG
**Severity:** HIGH
**Security:** yes
**Repro steps:**
1. POST /api/users with name="' OR '1'='1"
2. Observe 500 with a database error in the body

Filed: private, see Security findings
```

- Full reproduction details: exact input, response, and severity.
- Credentials and personal data appear as `<redacted:…>`, in both the request and the response.
- Bodies are truncated to 2 KB.

## Severity

Rate each bug by its impact, in every mode:

| Severity | When |
|---|---|
| BLOCKER | Auth bypass, cross-user/tenant data exposure or change, forged webhook that changes state, injection that executes, or a bug that stops further testing |
| HIGH | Injection reaching the database or parser (errors, delays), mass assignment, weak webhook verification, 5xx on bad input with a stack trace |
| MEDIUM | No rate limit on login, 5xx without leaked details, duplicate records from races or retries |
| LOW | User enumeration, verbose but harmless errors, inconsistent status codes |

## Security findings

Mark a bug **Security: yes** if it is a BLOCKER or HIGH in auth, authorization, injection, webhook verification, SSRF, mass assignment or data exposure. Security bugs must never go to a place more people can read than the repository itself:

| `issue_tracker.security` in `.qa/config.yml` | Filing |
|---|---|
| `github-advisory` | Draft a private repository security advisory (`POST repos/{owner}/{repo}/security-advisories`). If the API refuses, fall back to `report-only` and say so |
| `private-tracker` | The configured tracker, only if `issue_tracker.security_private: true` confirms the project or team is restricted |
| `report-only` (default when unset) | Do not file. Keep the details in the run file only and list the bug as `security — not filed` |

Never file a security bug as a normal issue in a public repository. If you file to GitHub, first check `gh api repos/{owner}/{repo} --jq .private`. If the repository is public, use `report-only`.

The public title (in reports, summaries and normal issues) must not reveal the payload or the vulnerable parameter: `[QA-ApiAdversary] Security issue in POST /api/users`, not `SQL injection in name`.

## Provider-Specific Filing (non-security bugs)

**Linear** (`issue_tracker.detected: linear`):
- Title: `[QA-ApiAdversary] <description>`
- Labels: `["Bug", "QA"]`
- Priority: BLOCKER=1, HIGH=2, MEDIUM=3, LOW=4

**GitHub** (`issue_tracker.detected: github`):
- Title: `[QA-ApiAdversary] <description>`
- Labels: `["bug", "qa"]`

**Jira** (`issue_tracker.detected: jira`):
- Title: `[QA-ApiAdversary] <description>`
- Labels: `["bug", "qa"]`

**None**: Include ALL details in output — orchestrator collects them into the QA summary.

## BLOCKER — Signal Early Termination

If a BLOCKER prevents further testing (for example the auth endpoint is down, the database is unreachable, or every request returns 500), stop testing. Emit this signal before your final output so the orchestrator can surface it separately:

```
STOPPED_EARLY: true
BLOCKER: <short description> — <N> tests skipped
```

Do not continue testing other endpoints when a BLOCKER makes results unreliable.

**Why it matters:**

Vague bug reports waste engineer time on reproduction. Unfiled bugs get forgotten. For adversarial testing the exact payload that triggered the bug IS the reproduction step, which is also why a security finding with its payload must stay private until it is fixed.
