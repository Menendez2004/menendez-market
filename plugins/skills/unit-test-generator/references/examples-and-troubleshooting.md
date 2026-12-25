# unit-test-generator: examples and troubleshooting

Moved out of SKILL.md so the skill body stays small in context.

## Examples

- **Generate:** "Write unit tests for `src/services/order-service.ts`" →
  Mode A detects pnpm + Vitest + `vi.mock` + `@faker-js/faker`, reuses
  `test/factories/order.ts`, writes `order-service.test.ts` with 9 cases and
  runs only that file with `pnpm exec vitest run`.
- **Fill gaps:** "Our `pricing.py` tests miss the discount branches" →
  Mode B maps existing cases, adds the 4 missing branch tests using the
  existing `factory_boy` factories.
- **Refactor:** "Clean up `user.test.js`, it is full of hardcoded users" →
  Mode C replaces the literals with a `userFactory`, moves shared state into
  `beforeEach`, and keeps all 12 assertions.

### Positive Trigger

User: "Add unit tests for the `calculateInvoice` function."

### Non-Trigger

User: "Run the QA agents against this PR." (use qa-orchestrator)
User: "Write an end-to-end Playwright test for checkout." (not a unit test)

## Troubleshooting

- Error: Cannot tell which package manager the project uses
- Cause: No `packageManager` field, no lockfile, nothing in docs or CI
- Solution: Ask the user which one to use (suggest pnpm); never fall back
  to npm
- Expected behavior: Every command uses the package manager the user names

- Error: Coverage stays below 90% after covering every case
- Cause: The remaining lines are dead code or defensive branches with no
  seam to reach them from a unit test
- Solution: Report coverage per metric and each uncovered `file:line` with
  the reason, suggest the minimal production change, and ask the user; do
  not add ignore markers or assertion-free tests
- Expected behavior: The user decides whether to change the code or accept
  the gap

- Error: No fake-data library or factories in the project
- Cause: The repo never adopted one
- Solution: Ask the user to approve adding the standard library for the
  stack (`references/tooling-matrix.md`) as a dev dependency; do not fall
  back to hand-written data
- Expected behavior: Data comes from the approved library or the user
  provides another source

- Error: The unit cannot be isolated (instantiates its own dependencies,
  reads globals, calls `new Date()` directly)
- Cause: The production code has no seam for injection
- Solution: Use the framework's module mocking or fake timers; if there is
  no seam at all, report it and suggest the minimal refactor, but do not
  make it yourself
- Expected behavior: The test isolates the unit without changing it

- Error: A new test fails against the current code
- Cause: Either the test is wrong or the code has a bug
- Solution: Re-read the unit and the test; if the test is right, report it
  under "Suspected bugs" and ask the user whether to fix the code or keep
  the test as a failing reproduction — never weaken, skip or delete it
- Expected behavior: The user decides how to handle the bug
