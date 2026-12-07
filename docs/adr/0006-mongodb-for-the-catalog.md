# ADR-006 MongoDB for the catalog

- **Problem:** Second kind of data store required; catalog data is document-shaped (movies with genres, nested metadata).
- **Options:** Keep everything in PostgreSQL; MongoDB.
- **Decision:** MongoDB for movies, halls and shows.
- **Why:** Natural fit for flexible movie metadata; satisfies "at least two different ways of storing data".
- **Consequences:** Separate backup tool (`mongodump`); WiredTiger cache capped to save RAM.
