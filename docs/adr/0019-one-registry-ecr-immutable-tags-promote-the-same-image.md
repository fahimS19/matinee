# ADR-019 One registry (ECR), immutable tags, promote the same image

- **Problem:** PROD must run exactly the build that passed DEV.
- **Options:** Rebuild per environment; separate registries; one registry with immutable tags.
- **Decision:** All images in ECR with tag immutability and scan on push; tag = 7-char git SHA; DEV and PROD reference the same tag. DEV pulls with a short-lived ECR token refreshed by a Jenkins job.
- **Why:** Same tag in an immutable repo = same bytes; no rebuild drift.
- **Consequences:** DEV depends on ECR (internet) for pulls.
