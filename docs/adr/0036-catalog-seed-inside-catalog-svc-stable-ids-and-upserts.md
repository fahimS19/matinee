# ADR-036 Catalog seed inside catalog-svc, stable ids and upserts

- **Problem:** There is no admin UI, so movies, halls and shows must be loaded by a script, in every environment and every day (shows are dated). ARCHITECTURE.md §11 had a separate `tools/seed/` folder.
- **Options:** Separate `tools/seed` program and image; `mongoimport` of JSON files; a `seed` command inside catalog-svc.
- **Decision:** `npm run seed` in catalog-svc (`src/seed.ts`, data in `src/seed-data.ts`), shipped in the same image, so it can run as a Kubernetes Job later. Ids are stable strings derived from the data (`mv-001`, `hall-1`, `sh-2026-12-03-h1-1830`); each show's movie and price depend only on its own date. Every document is upserted by `_id` (`replaceOne … upsert`); nothing is deleted. It loads today and the next 7 days in Asia/Dhaka.
- **Why:** One image and one set of types for the service and its data; no extra image to build and scan. Stable ids plus upserts make the seed safe to re-run any day: it never duplicates and only adds new days.
- **Consequences:** Seed data changes need a catalog-svc release. Old shows stay in the database (small: 11 shows a day). Something must run the seed daily so future days exist (CronJob, decided with the Kubernetes manifests).
