# ADR-005 One PostgreSQL server, one database and login per service

- **Problem:** user, booking and payment need relational storage; each must own its data; RDS is not allowed and RAM is scarce.
- **Options:** One server per service; one server with separate databases and logins; shared schema.
- **Decision:** One PostgreSQL server; databases `users`, `bookings`, `payments`; logins `user_svc`, `booking_svc`, `payment_svc`, each limited to its own database; read-only `etl_reader` for the export.
- **Why:** Ownership is enforced by credentials while running one process instead of three.
- **Consequences:** The server is a shared failure point (documented). Splitting later is a config change.
