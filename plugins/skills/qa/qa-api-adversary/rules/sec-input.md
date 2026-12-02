---
title: Test input validation with adversarial payloads
impact: HIGH
tags:
  - qa
  - security
  - input-validation
  - injection
---

## Rule

For every endpoint that accepts user input, test missing required fields (one at a time), invalid types, boundary values, injection probes, mass assignment and abusive sizes. Every 5xx on bad input is a bug. Use only the non-destructive probes in `rules/std-scope.md`.

**Incorrect (input validation):**

```
# Only tests with one bad input
1. POST /api/users with empty name → 400 ✓
# Stops here — no boundary values, no injection, no type mismatches
```

- Error: Tested only one validation case out of dozens of possible invalid inputs.
- Cause: Agent lacked systematic coverage of input validation categories.

**Correct (input validation):**

```
1. POST /api/users with name="" → 400 ✓ (empty string)
2. POST /api/users with name=null → 400 ✓ (null value)
3. POST /api/users with name=12345 → 400 ✓ (wrong type)
4. POST /api/users with name="A"*10000 → 400 ✓ (boundary length)
5. POST /api/users with email missing → 400 ✓ (missing required field)
6. POST /api/users with name="' OR '1'='1" → 400, or 201 stored verbatim ✓ (no SQL error, no 500)
7. POST /api/users with name="<script>alert(1)</script>" → 201, and GET returns it as data / escaped ✓
8. POST /api/users with role="admin", is_admin=true → 201 and the user is NOT admin ✓ (mass assignment)
9. POST /api/users with extra_field="test" → 201 or 400, per the plan's policy ✓ (unknown fields)
```

- An injection probe passes when the input is rejected **or** stored and returned as inert data. It fails when you see a 5xx, a database or parser error in the body, a measurable delay from a time-based probe, or the input executed or reflected unescaped in HTML.
- For mass assignment, verify the effect with a follow-up GET (`role` is still `user`), not only the status code.

## Categories

| Category | Probes |
|---|---|
| Types | string↔number, array instead of object, object instead of string, boolean as string |
| Numbers | `0`, `-1`, `2147483648`, `9007199254740993`, `1e309`, `NaN`, decimals where an integer is expected |
| Strings | `""`, whitespace only, 10K chars, Unicode (`ñ`, emoji, RTL `‮`), null byte `\u0000` |
| Injection | SQL, NoSQL, command and template (`{{7*7}}`, `${7*7}`) probes from `rules/std-scope.md` |
| Mass assignment | `role`, `is_admin`, `owner_id`, `tenant_id`, `price`, `status`, `verified`, `balance` |
| Path / file | `../../etc/passwd`, `%2e%2e%2f`, absolute paths in filename or path parameters |
| URLs (SSRF) | In any field that takes a URL (avatar, callback, import): the SSRF probes in `rules/std-scope.md` |
| Pagination | `limit=1000000`, `limit=-1`, `page=-1`, `offset=99999999`, `sort=nonexistent_column` |
| Size / shape | Body near the size limit, JSON nested 1,000 deep, array of 100K items, duplicate keys |
| Malformed | Missing `Content-Type`, wrong `Content-Type` (`text/plain` with JSON), invalid JSON, empty body, trailing garbage |

**Why it matters:**

APIs that crash on unexpected input (500 errors) expose stack traces, leak implementation details, and can be exploited for denial of service. Mass assignment and missing pagination limits let attackers escalate privileges or dump whole tables. Proper validation returns clear 4xx errors.
