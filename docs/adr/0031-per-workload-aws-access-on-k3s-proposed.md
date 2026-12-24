# ADR-031 Per-workload AWS access on k3s

- **Problem:** k3s has no IRSA/Pod Identity; the data guideline wants the export job to have its own role.
- **Options:** Instance role for everything; instance role + `sts:AssumeRole` into `role-export` for the export job; self-hosted IRSA (OIDC discovery in S3).
- **Decision:** Minimal instance role; export job assumes `role-export` (S3 data-raw write + Databricks token read only). Self-hosted IRSA is a stretch goal.
- **Why:** Keeps least privilege without extra components.
- **Consequences:** Any pod that can reach IMDS could assume the role; mitigated by NetworkPolicy egress rules. Verify the boundary allows `sts:AssumeRole` between own roles.
- **Checked 9 Dec 2026 (#661149):** from the PROD instance (credentials of `trainee-30246-matinee-role-ec2`), `aws sts assume-role` into `trainee-30246-matinee-role-export` returned `assumed-role/trainee-30246-matinee-role-export/adr031-check`. The boundary allows it; the instance-role + AssumeRole option works.
- **Accepted 23 Dec 2026 (#661199):** in use in PROD since 18 Dec: the data-export job assumes `role-export` from `role-ec2` and writes to S3 data-raw every working day (#661180, #661193); every other pod uses `role-ec2`. Self-hosted IRSA was not built. The open IMDS for third-party namespaces is an accepted risk in ADR-075.
