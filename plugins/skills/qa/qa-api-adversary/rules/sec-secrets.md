---
title: Keep credentials and personal data out of commands, output and reports
impact: CRITICAL
tags:
  - qa
  - security
  - secrets
  - redaction
---

## Rule

Never let a credential value appear in a command line, the transcript, a file you write, or an issue. Read only the `.env.qa` keys you need, inside the command that uses them. Redact credentials and personal data in **responses** as well as requests.

### 1. Loading keys

- Never open `.env.qa` with `Read`, `cat`, `grep` without `-q`, or `source`. `Read` puts every secret in context, and `source` runs the file as shell.
- Shell state does not persist between Bash calls, so load each key inside the command that uses it:

```bash
envqa() { sed -n "s/^\(export \)\{0,1\}$1=//p" .env.qa | head -1 | sed -E "s/^(['\"])([^'\"]*)\1.*$/\2/; t; s/[[:space:]]+#.*$//; s/[[:space:]]+$//"; }
QA_AUTH_TOKEN=$(envqa QA_AUTH_TOKEN)
```

- To check whether keys are set, run `python3 <skill-dir>/scripts/envqa.py check QA_AUTH_TOKEN QA_ADMIN_PASSWORD`, which prints only `set` or `missing`. Never print a key's value.

### 2. Sending credentials

- Pass headers from a variable through process substitution, so the value is never in curl's argv (`printf` is a shell builtin):

```bash
curl -sS -H @<(printf 'Authorization: Bearer %s\n' "$QA_AUTH_TOKEN") "$QA_API_URL/api/orders"
```

- Never type a token, password or secret literally in a command.
- Never use `curl -v`, `--trace` or `--trace-ascii`: they print the request's auth headers. Use `-sS -o body.json -w '%{http_code}'` and `-D headers.txt` when you need the headers, then redact them before showing them.
- Sign webhooks with `scripts/sign_webhook.py`, which reads the secret by key name. Never pass a secret to `openssl -hmac`, because that puts it in the process list.

### 3. Redacting output

Before anything goes into your output, the run file, a report or an issue, replace these with `<redacted:KEY>` (the `.env.qa` key name) or with `<redacted:kind>`:

| Where | What |
|---|---|
| Request | `Authorization`, `Cookie`, API-key headers, passwords, signing secrets, signatures |
| Response headers | `Set-Cookie`, `Authorization`, any `*-Token` header |
| Response body | Access/refresh/ID tokens, session IDs, API keys, connection strings (`postgres://user:pass@…`), private keys |
| Personal data | Emails, names, phone numbers, addresses, document IDs of **real or other** users. Keep only the resource ID and field names |

- Use `scripts/redact.py` for the mechanical part. It replaces every secret value from `.env.qa` (raw, URL-encoded and JSON-escaped) with `<redacted:KEY>`, plus credential headers, JWTs, token and password fields, `user:pass@` in URLs, private keys and emails:

```bash
python3 <skill-dir>/scripts/redact.py --truncate 2048 resp.headers resp.json   # before showing a response
python3 <skill-dir>/scripts/redact.py --in-place .dev/qa/<run-id>/qa-api-adversary.md   # before returning
```

- The script does not catch names, phone numbers, addresses or free-text personal data. Read its output and redact those by hand.
- Truncate response bodies to 2 KB (`--truncate 2048`). The cut is marked `…[truncated N bytes]`.
- For a cross-user / IDOR bug, record *which fields* leaked, not their values: `"response contained User A's email, phone, address (values redacted)"`.
- Stack traces: keep the exception type and top frames, and redact hostnames, paths with usernames, and credentials.

**Incorrect (secrets):**

```
**Input:** curl -v -H "Authorization: Bearer eyJhbGciOi…" https://staging/api/users/42
**Response:** 200 {"email":"maria@cliente.com","phone":"+52 55…","token":"eyJ…"}
```

**Correct (secrets):**

```
**Input:** GET /api/users/42 — Authorization: <redacted:QA_TEST_USER_2_TOKEN>
**Response:** 200 — body has User A's email, phone, token (values redacted)
```

**Why it matters:**

QA output is copied into run files, committed reports and issue trackers. A token in a report is a live credential for anyone who can read the repository. Leaked personal data from an IDOR test turns a finding into a data breach.
