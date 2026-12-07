# ADR-013 Data stores as own StatefulSets with official images

- **Problem:** PostgreSQL, MongoDB, Redis and RabbitMQ must run in the cluster (no managed services allowed).
- **Options:** Bitnami Helm charts; operators (CloudNativePG, MongoDB operator); own manifests with official images.
- **Decision:** Own StatefulSet manifests using official images with pinned tags.
- **Why:** Fully explainable, lowest memory, no operator overhead, avoids Bitnami's image distribution changes.
- **Consequences:** Backups, init (databases, logins) and upgrades are scripted by us.
