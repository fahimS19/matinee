# ADR-037 catalog-svc has no authentication

- **Problem:** ARCHITECTURE.md §2.2 listed `JWT_PUBLIC_KEY_FILE` for catalog-svc, but §2.3 makes listing movies and shows public, and catalog-svc has no other routes.
- **Options:** Load the key anyway for future protected routes; no JWT code in catalog-svc.
- **Decision:** catalog-svc has only public, read-only routes and no JWT verification or key. ADR-008 applies to services with protected routes (booking-svc; user-svc for `/me`).
- **Why:** Code that is never used is still code to explain, configure and mount; a missing key would otherwise be a startup failure for no benefit.
- **Consequences:** If catalog-svc ever gets a write or private route, it adds verification as in ADR-008 and takes the key again. Its NetworkPolicy and gateway route stay the same.
