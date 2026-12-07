# ADR-020 Secrets: SSM + External Secrets (PROD), Sealed Secrets (DEV)

- **Problem:** No secrets in code or images; AWS guideline says Parameter Store for secrets.
- **Options:** Plain Kubernetes Secrets; SOPS; Sealed Secrets; External Secrets + SSM.
- **Decision:** PROD: SSM Parameter Store (SecureString) → External Secrets Operator using the instance role. DEV: Sealed Secrets (encrypted in Git).
- **Why:** PROD secrets live in AWS, outside Git, auditable; DEV has no AWS identity in-cluster, and Sealed Secrets works natively with Argo CD.
- **Consequences:** Two mechanisms; the secret names and keys are identical in both environments so apps don't notice.
