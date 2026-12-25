# api-handoff: examples and troubleshooting

Moved out of SKILL.md so the skill body stays small in context.

## Examples

- **Backend → Frontend:** "Write the handoff for the front for the new
  orders endpoint" → Mode A reads `orders.controller.ts`,
  `create-order.dto.ts` and the global exception filter, writes
  `.dev/handoffs/2026-10-09-create-order.handoff.md` with
  `POST /api/v1/orders`, its body table, 201/400/401/409/422 responses and
  6 acceptance criteria for the checkout screen.
- **Frontend → Backend:** "The product page needs reviews, write the
  handoff for backend" → Mode B reads `ProductReviews.tsx` and the
  existing `GET /products/:id` conventions, writes a `draft` handoff for
  `GET /api/v1/products/{productId}/reviews` with cursor pagination and 2
  open questions (sort order, max page size).
- **Implement:** "Implement `.dev/handoffs/2026-10-09-create-order.handoff.md`"
  → Mode C validates it, adds `createOrder()` to the API client with the
  documented types, maps 409 and 422 to the specified UI states, and
  reports 6/6 acceptance criteria met.

### Positive Trigger

User: "Hazme el handoff para backend del endpoint que necesito para el
carrito."

### Non-Trigger

User: "Write the OpenAPI spec for the whole API." (full spec generation,
not a handoff)
User: "Write unit tests for the orders controller." (use
unit-test-generator)

## Troubleshooting

- Error: Cannot find the route definition
- Cause: Routes registered dynamically, file-based routing, or a gateway
  in front of the service
- Solution: Use `references/contract-discovery.md` for the framework; if
  the path is still unknown, run the app's route listing command if one
  exists, otherwise mark the path `TBD` and ask
- Expected behavior: The path in the handoff is the one a client calls

- Error: The error response shape is unclear
- Cause: A global exception filter/handler rewrites errors
- Solution: Read the global handler and document its envelope once under
  **Conventions**; per endpoint, list only status, code and when
- Expected behavior: The receiver can parse every error

- Error: Validator fails on `ready` with open questions
- Cause: Something is still undecided
- Solution: Ask the user to decide, or ship it as `draft`
- Expected behavior: `ready` means implementable without questions

- Error: (Mode C) The real endpoint differs from the handoff
- Cause: The handoff is stale or the other side deviated
- Solution: Implement against the handoff only where it is verifiably
  correct; report each difference under Contract mismatches and ask
  which side changes
- Expected behavior: No silent deviations in either codebase
