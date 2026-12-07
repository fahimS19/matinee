# ADR-035 Database schema created by the service at startup (embedded, idempotent SQL)

- **Problem:** user-svc, booking-svc and payment-svc need their tables to exist in DEV, PROD, `docker compose` and after a full rebuild, with no manual step.
- **Options:** A migration tool (golang-migrate, Flyway, Alembic) run as a Job or init container; tables created by the platform's PostgreSQL init script; each service runs its own embedded SQL at startup.
- **Decision:** Each service embeds one `schema.sql` written to be idempotent (`CREATE TABLE IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`) and runs it at startup, retrying every 2 s for up to 30 s, then exits. The platform (PostgreSQL init) creates only the databases and logins (ADR-005); services never do. Logins therefore need `CREATE` on their own database's `public` schema.
- **Why:** No extra tool, image or Job; the schema ships with the code that uses it, so the same image works everywhere; the table definition is readable in one file.
- **Consequences:** No version table and no down-migrations. Later changes must stay additive and idempotent (`ALTER TABLE … ADD COLUMN IF NOT EXISTS`); a destructive change would need a new ADR (e.g. adopt a migration tool). With several replicas starting together, the statements are idempotent, so concurrent runs are safe.
