# code-pattern-review: examples and troubleshooting

Moved out of SKILL.md so the skill body stays small in context.

## Examples

- **Folder, pattern given:** "Revisa si `src/orders` sigue arquitectura
  hexagonal" → Mode B. Conformance 3/7: `domain/Order.ts:3` imports
  `typeorm`, `OrderService` instantiates `PostgresOrderRepository`
  directly (`application/OrderService.ts:12`, DIP), and there is no port
  for payments. Actual pattern: layered with an ORM-coupled domain.
  Quick win: extract `OrderRepository` port; planned: move entities off
  TypeORM decorators.
- **File, no pattern declared:** "¿Qué deuda técnica tiene
  `controllers/userController.js`?" → Mode A. No declared pattern; the
  repo's convention is Express MVC with `services/`. The controller
  bypasses it with SQL inline (`:48`, `:97`), a 140-line `update`
  handler, a duplicated validation block (`:20-41` and `:110-131`), and
  three `// TODO: fix` markers from 2023.
- **Architecture:** "Haz una revisión de arquitectura del repo" → Mode C.
  README declares Clean Architecture; `use-cases/` follows it, but
  `shared/utils/` (1 900 lines, imported by 41 files) has become a big
  ball of mud and is the top debt item.

### Positive Trigger

User: "¿Este módulo cumple con el patrón repository y con SOLID?"
User: "Review the architecture of src/billing and list the tech debt."

### Non-Trigger

User: "Audit these endpoints for security issues." (use
endpoint-security-audit)
User: "Write unit tests for this service." (use unit-test-generator)
User: "Explain what the SOLID principles are." (answer directly; no code
to review)

## Troubleshooting

- Error: No expected pattern can be found
- Cause: No docs, no framework convention, inconsistent folders
- Solution: Say so in the report, identify the actual pattern(s) per
  folder, judge internal consistency and SOLID, and add "Which pattern
  should this code follow?" under Open questions
- Expected behavior: The review still gives a verdict on consistency and
  a debt inventory

- Error: The scope is too large to read every file
- Solution: Run `scripts/debt_scan.py` and `git log` churn first; review
  every module at the convention level, and go file-by-file only in the
  largest, most-changed and most-imported ones. State the sampling in the
  report
- Expected behavior: The report says exactly what was read in depth

- Error: Writing the report file is refused (read-only session, or a
  harness that wants subagents to answer in text)
- Solution: Do not work around it with shell redirection. Return the full
  report, in the template's structure, in your reply, followed by the
  summary block, and say the file was not written
- Expected behavior: The caller still receives every finding with evidence

- Error: The scanner flags something that is fine (generated file, a
  table-driven test, a deliberately long switch over an enum)
- Solution: Drop it, or mention it under the item as "checked, not debt"
- Expected behavior: No scanner output reaches the report unconfirmed
