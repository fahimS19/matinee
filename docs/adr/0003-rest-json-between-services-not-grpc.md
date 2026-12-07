# ADR-003 REST/JSON between services, not gRPC

- **Problem:** booking-svc must call catalog-svc and payment-svc directly.
- **Options:** REST/JSON; gRPC.
- **Decision:** REST/JSON over HTTP.
- **Why:** No code generation across three languages, debuggable with `curl`, routable by Traefik, enough for the traffic.
- **Consequences:** No schema enforcement by the transport; contracts are documented in ARCHITECTURE.md §2.4 and covered by tests.
