# ADR-001 Write own application code

- **Problem:** Need a cinema booking app with ≥ 4 services, ≥ 2 data stores, sync + async communication, > 1 language — and every line must be explainable.
- **Options:** Open-source project; own code (AI-assisted); mix.
- **Decision:** Own code, minimal features.
- **Why:** Open-source cinema apps rarely match the required shape and are hard to explain line by line. Own code fixes languages, stores and contracts to the platform's needs. Features earn no marks.
- **Consequences:** Week 1 time goes into writing the app; scope must stay tiny (browse, hold, pay, ticket).
