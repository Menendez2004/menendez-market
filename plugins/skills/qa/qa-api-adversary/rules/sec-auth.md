---
title: Test security boundaries on every authenticated endpoint
impact: CRITICAL
tags:
  - qa
  - security
  - authentication
  - authorization
---

## Rule

For every endpoint marked `auth: required` in the test plan, test authentication (who you are) and authorization (what you may touch). A protected endpoint that accepts a request it should reject is a HIGH bug, or a BLOCKER if it exposes or changes another user's or tenant's data.

**Incorrect (auth boundary):**

```
# Only tests with valid credentials
1. POST /api/orders with valid JWT → 201 ✓
2. GET /api/orders/123 with valid JWT → 200 ✓
# Never tested what happens without auth
```

- Error: Only tested the happy path — never verified that authentication is enforced.
- Cause: Agent treated auth as a setup step rather than a test target.

**Correct (auth boundary):**

```
# Authentication
1. POST /api/orders with NO auth header → 401 ✓
2. POST /api/orders with expired JWT → 401 ✓
3. POST /api/orders with malformed JWT ("Bearer garbage") → 401 ✓
4. POST /api/orders with JWT re-encoded as alg "none", signature removed → 401 ✓
5. POST /api/orders with JWT whose payload was edited (sub/role) but signature kept → 401 ✓
# Authorization
6. GET /api/orders/123 with User B's JWT (User A's order) → 403/404 ✓   (BOLA / IDOR)
7. PATCH /api/orders/123 with User B's JWT → 403/404 ✓
8. GET /api/orders/123 with a token from another tenant/organization → 403/404 ✓
9. DELETE /api/admin/users/5 with a regular user's JWT → 403 ✓          (BFLA)
10. Same request via X-HTTP-Method-Override: DELETE on a POST → rejected ✓
# Baseline
11. POST /api/orders with valid JWT → 201 ✓
```

- Test missing, expired, malformed, unsigned and tampered tokens.
- Test cross-user, cross-tenant and user-to-admin access on reads **and** writes.
- The baseline request shows the endpoint works, so any failure is in auth enforcement, not the endpoint.
- Build tampered JWTs locally from your own test token (`python3` + `base64`, no network). Never use a real user's token.

## Login and token endpoints

- Brute force: about 20 wrong passwords for **your own** test user, within the request limits in `rules/std-scope.md`. Expect 429 or a lockout. No rate limit at all is a MEDIUM bug.
- User enumeration: compare the status, body and response time for an unknown email against a wrong password on a known email. A difference is a LOW bug.
- Logout and refresh: after logout or a password change, an old access or refresh token must be rejected.

## CORS (browser-facing APIs)

Send `Origin: https://evil.example` with `Access-Control-Request-Method` (preflight) and a plain authenticated GET. A response that reflects `Access-Control-Allow-Origin: https://evil.example` together with `Access-Control-Allow-Credentials: true` is a HIGH bug.

## Recording cross-user findings

When a test returns another user's data, record which fields came back, never their values (`rules/sec-secrets.md`).

**Why it matters:**

Broken object-level and function-level authorization are the top two risks in the OWASP API Security Top 10. An endpoint that accepts requests without valid auth, or returns another user's data, can lead to a data breach.
