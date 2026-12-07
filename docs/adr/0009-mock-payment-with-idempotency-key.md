# ADR-009 Mock payment with idempotency key

- **Problem:** Payments are required for the flow but integrations are out of scope (instructor guidance).
- **Options:** Real sandbox gateway; mock service.
- **Decision:** payment-svc approves every card except `4000000000000002`; `idempotency_key` (= booking ID) is UNIQUE; a repeated key returns the stored result. Only the last 4 digits are stored.
- **Why:** Gives a real service boundary, a failure path for demos, and safe retries, with no external dependency.
- **Consequences:** No real money flow; documented as a mock. Because only the last 4 digits are stored, a repeated key is compared on booking, user, amount, currency and last 4 digits: a different card with the same last 4 digits counts as the same request (returns the stored result, not `409`).
