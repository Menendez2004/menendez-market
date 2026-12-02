---
title: Test race conditions with truly concurrent requests
impact: MEDIUM
tags:
  - qa
  - edge-case
  - race-condition
  - concurrency
---

## Rule

For operations that can conflict (create/delete, enable/disable, add/remove, spend/redeem, stock decrement), send the requests **in parallel**, not one after another, and verify the final state is consistent. Stay within the concurrency limit in `rules/std-scope.md` (10 by default).

**Incorrect (race condition):**

```
# Sequential requests with delays never overlap on the server
1. Add reaction to post → 200 ✓
2. Wait 5 seconds
3. Remove reaction from post → 200 ✓
4. Verify: no reaction ✓
```

- Error: The requests never overlap, so there is no race window to test.
- Cause: Agent simulated a user, not concurrent clients.

**Correct (race condition):**

```bash
# 10 identical requests released together. A <(…) pipe can be read only once,
# so parallel curls share a header file readable only by you, deleted at the end.
HDR=$(mktemp) && chmod 600 "$HDR" && printf 'Authorization: Bearer %s\n' "$QA_AUTH_TOKEN" > "$HDR"
seq 10 | xargs -P10 -I{} curl -sS -o /dev/null -w '%{http_code}\n' -X POST -H @"$HDR" \
  -H 'Content-Type: application/json' --data-binary @redeem.json "$QA_API_URL/api/coupons/redeem"
rm -f "$HDR"
```

```
1. Redeem a single-use coupon ×10 in parallel → exactly one 200, the rest 409/400 ✓
2. Order the last unit in stock ×10 in parallel → stock is 0, not negative; one order ✓
3. Add + remove a reaction in parallel → final state matches the last committed operation, no orphan ✓
4. Submit the same form ×5 in parallel → only 1 record created ✓
```

- The requests overlap on the server, which is what opens the race window.
- Verify the final state with a follow-up GET, not only the status codes.

**Why it matters:**

Race conditions cause double spending, overselling, duplicate records and orphaned state. They are hard to hit by hand but easy to trigger with concurrent requests, and attackers use exactly that.
