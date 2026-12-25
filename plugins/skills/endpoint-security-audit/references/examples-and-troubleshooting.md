# endpoint-security-audit: examples and troubleshooting

Moved out of SKILL.md so the skill body stays small in context.

## Examples

- **Full audit:** "Audita la seguridad de los endpoints de este repo" →
  Mode A maps 23 Express routes under `/api`, traces each, and reports
  `GET /api/orders/:id` returns any order by ID (BOLA, `routes/orders.js:14`),
  `GET /api/search` concatenates `q` into SQL (`services/search.js:8`), and
  the global error handler returns `err.stack` (`app.js:41`).
- **Targeted:** "Is `POST /invoices/{id}/pay` safe?" → Mode B traces the
  FastAPI route into `billing/service.py` and finds the amount is taken
  from the request body instead of the invoice, and two concurrent calls
  can both pay (no lock, no idempotency key).
- **Diff:** "Review the security of the endpoints in my PR" → Mode C audits
  the 3 changed routes plus the shared `uploadService.save()` they now call.

### Positive Trigger

User: "Revisa si las rutas de mi API tienen problemas de seguridad."
User: "Check the handlers in src/controllers for auth bugs before release."

### Non-Trigger

User: "Run adversarial tests against staging." (live testing: use
qa-api-adversary)
User: "Write unit tests for the orders controller." (use
unit-test-generator)
User: "Document this endpoint for the frontend." (use api-handoff)

## Troubleshooting

- Error: The script finds no routes
- Cause: Unsupported framework, routes built at runtime, or a gateway
  config defines them
- Solution: Search for the framework's server bootstrap and router
  objects (`references/route-discovery.md`), OpenAPI specs, gateway files
  (`serverless.yml`, API Gateway, Kong, nginx `location` blocks)
- Expected behavior: The route map lists the paths a client can call

- Error: Unsure whether auth applies to a route
- Cause: Global guards, middleware ordering, or an `@Public()` style opt-out
- Solution: Resolve the full chain from app bootstrap to handler; if a
  gateway enforces it outside the repo, list it under Needs verification
- Expected behavior: Each route's auth column is a fact, not a guess

- Error: Writing the report file is refused (read-only session, or a
  harness that wants subagents to answer in text)
- Solution: Do not work around it with shell redirection. Return the
  complete report, in the template's structure, in your reply, followed by
  the summary block, and say the file was not written
- Expected behavior: The caller still receives every finding with its
  evidence and trigger

- Error: The handler calls code you cannot read (a compiled package, an
  external service)
- Solution: Audit up to the boundary, state what the boundary must
  guarantee, and add it to Needs verification
- Expected behavior: The report says exactly where coverage stops
