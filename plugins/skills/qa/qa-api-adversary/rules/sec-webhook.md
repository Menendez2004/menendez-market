---
title: Test webhook signature verification and replay protection
impact: HIGH
tags:
  - qa
  - security
  - webhook
  - signature
---

## Rule

For every webhook in the test plan, read its `Signing` fields (header name, signed-string template, prefix, algorithm, encoding, timestamp tolerance, secret key name) and test the cases below. Sign with `scripts/sign_webhook.py`. A webhook that accepts any of the negative cases is a HIGH bug, or a BLOCKER if it triggers a state change such as a payment, an order or a role change.

```bash
printf '%s' '{"id":"evt_qa_1","type":"order.paid"}' > body.json
read TS SIG < <(python3 <skill-dir>/scripts/sign_webhook.py --key QA_WEBHOOK_SECRET \
  --body-file body.json --template '{timestamp}.{body}' --prefix 'sha256=')
curl -sS -o resp.json -w '%{http_code}\n' -X POST "$QA_API_URL/webhooks/orders" \
  -H 'Content-Type: application/json' -H "X-Signature-Timestamp: $TS" \
  -H @<(printf 'X-Signature: %s\n' "$SIG") --data-binary @body.json
```

Send the body with `--data-binary @file`, never `-d` with an inline string: `-d` strips newlines, so the bytes sent would no longer be the bytes signed.

| # | Case | How | Expected |
|---|---|---|---|
| 1 | Valid (baseline) | Signed body, current timestamp | 2xx |
| 2 | Missing signature | Drop the signature header | 401/403 |
| 3 | Wrong signature, right length | Flip the last hex character of a valid signature | 401/403 |
| 4 | Wrong length / garbage | `sha256=abc` | 401/403, not 500 |
| 5 | Body tampered | Sign body A, send body B | 401/403 |
| 6 | Expired timestamp | `--age` greater than the tolerance (e.g. 400 for 5 min) | 401/403 |
| 7 | Future timestamp | `--timestamp` 1 hour ahead | 401/403 |
| 8 | Replay | Send case 1 again, same signature and timestamp | 2xx with no second state change, or 409 |
| 9 | Wrong scheme | Valid HMAC but a different prefix or algorithm | 401/403 |

Case 3 must keep the right length. A signature of the wrong length is rejected by a length check before the HMAC compare, so it never tests the compare itself.

**Why it matters:**

An unverified webhook lets anyone fake events: mark orders paid, grant roles, trigger refunds. Without timestamp and replay checks, one captured legitimate request can be resent forever.
