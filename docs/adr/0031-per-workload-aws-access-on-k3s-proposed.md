# ADR-031 Per-workload AWS access on k3s — Proposed

- **Problem:** k3s has no IRSA/Pod Identity; the data guideline wants the export job to have its own role.
- **Options:** Instance role for everything; instance role + `sts:AssumeRole` into `role-export` for the export job; self-hosted IRSA (OIDC discovery in S3).
- **Decision (proposed):** Minimal instance role; export job assumes `role-export` (S3 data-raw write + Databricks token read only). Self-hosted IRSA is a stretch goal.
- **Why:** Keeps least privilege without extra components.
- **Consequences:** Any pod that can reach IMDS could assume the role; mitigated by NetworkPolicy egress rules. Verify the boundary allows `sts:AssumeRole` between own roles.
