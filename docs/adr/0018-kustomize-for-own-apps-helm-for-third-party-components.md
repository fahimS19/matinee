# ADR-018 Kustomize for own apps, Helm for third-party components

- **Problem:** Need per-environment configuration and a simple way for Jenkins to change one image tag.
- **Options:** Helm everywhere; Kustomize everywhere; mix.
- **Decision:** Kustomize `base` + `overlays/{dev,prod}` per service; Jenkins uses `kustomize edit set image`. Third-party (Argo CD, Argo Rollouts, kube-prometheus-stack, External Secrets, Sealed Secrets, Fluent Bit) via Helm charts with values in the repo.
- **Why:** Plain YAML for our apps is easy to read and diff; Helm is how third-party tools are distributed.
- **Consequences:** Two templating styles to know.
