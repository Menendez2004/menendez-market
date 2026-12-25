# merge-readiness-review: examples and troubleshooting

Moved out of SKILL.md so the skill body stays small in context.

## Examples

- **Branch into develop:** "¿Puedo mergear `feat/coupons` a `develop`?"
  → Mode B. No textual conflicts, but `develop` renamed
  `calcTotal` → `computeTotal` in `cart/pricing.ts` (3 commits after the
  base) and `feat/coupons` calls `calcTotal` at `coupons/apply.ts:22`:
  typecheck passes on the branch, fails on the merged tree. ⛔ Not ready.
- **PR into main:** "Revisa el PR 87 contra main" → Mode C. Merged checks
  green; the PR changes the `GET /orders` response (`total` → string), and
  `admin-web/src/orders/table.tsx:41` still does arithmetic on it (no test
  covers it): ⚠️ Ready with conditions. ponytail flags a new `lodash.clonedeep`
  dependency where `structuredClone` is already used in the repo.
- **Current branch:** "¿Esto rompe algo si lo mergeo a release/2.3?" →
  Mode A. Two migrations with the same timestamp prefix as one already on
  `release/2.3`: ⛔ Not ready until renumbered.
- **Endpoints to check:** a change to `utils/money.ts:calcTotal` (tax now
  included) → P2 `GET /api/v1/orders/:id` (`routes/orders.ts:4` ←
  `services/orders.ts` ← `utils/money.ts`): check `total` on an order with
  several items against the previous value; P1 `DELETE /orders/:id` was
  re-pathed to `/orders/:orderId` (admin panel still calls the old path);
  GLOBAL: `middleware/auth.ts` changed → smoke-test one authenticated and
  one public endpoint per router.

### Positive Trigger

User: "Evalúa si mi rama se puede mergear a main sin romper nada."
User: "Merge check: feature/payments into staging."

### Non-Trigger

User: "Haz el merge de mi rama a develop." (a git action, not a review;
do it only if asked, outside this skill)
User: "Review the architecture of src/orders." (use code-pattern-review)
User: "Audit these endpoints for security issues." (use endpoint-security-audit)

## Troubleshooting

- Error: `git fetch` fails (no network, no remote, auth)
- Solution: Stop and report it with the error. Offer to run against the
  local target ref only if the user accepts that it may be stale; label
  the report "target not fetched"
- Expected behavior: No review silently judges against a stale target

- Error: `git merge-tree --write-tree` not supported (git < 2.38)
- Solution: The probe says so; detect conflicts with the merge in the
  temporary worktree instead (step 4)
- Expected behavior: Conflicts are still detected, without touching the user's tree

- Error: Checks need services, secrets or network that are not available
- Solution: Run what can run (typecheck, lint, build, unit tests); mark
  the rest "Not verified" with the reason; raise the verification of the
  affected flows by reading the call sites
- Expected behavior: The verdict states what was not verified and is at
  most "Ready with conditions"

- Error: The full test suite is too slow
- Solution: Run the tests of the changed area and of every consumer
  found in step 5; list the suites not run
- Expected behavior: The report says exactly which tests ran

- Error: Writing the report file is refused
- Solution: Return the full report in the template's structure in your
  reply and say the file was not written
- Expected behavior: The caller still receives every finding with evidence
