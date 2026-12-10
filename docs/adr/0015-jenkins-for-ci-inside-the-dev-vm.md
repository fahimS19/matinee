# ADR-015 Jenkins for CI, inside the DEV VM

- **Problem:** Need a CI server; the engineer knows Jenkins; the PROD server can't host it (one server, 4 GiB).
- **Options:** GitHub Actions; Jenkins on the laptop; Jenkins on the PROD server.
- **Decision:** Jenkins in Docker (Compose) on the DEV VM, outside k3s, configured as code (JCasC), polling GitHub.
- **Why:** Known tool; a broken cluster doesn't break CI; no inbound webhooks to the laptop needed.
- **Consequences:** CI runs only when the laptop is on. Jenkins needs AWS credentials to push to ECR: the engineer's key in the Jenkins credential store, used only to assume `role-ci` (ECR push only).
- **Changed by ADR-049 (10 Dec 2026):** no `role-ci` and not the engineer's key. Jenkins uses the access key of the CI user `trainee-30246-matinee-user-ci` (boundary, ECR push/pull on the matinee repositories only).
