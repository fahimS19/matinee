# ADR-017 Argo Rollouts canary with automatic rollback

- **Problem:** A bad release must be rolled back without downtime.
- **Options:** Plain Deployment rolling update + manual rollback; Argo Rollouts; Flagger.
- **Decision:** Argo Rollouts canary 20 % → 50 % → 100 % with Prometheus analysis (error rate, p95 latency); abort on failure. Services behind the gateway (frontend, user-svc, catalog-svc, booking-svc) split traffic by changing the weights on their Gateway API `HTTPRoute` through the Argo Rollouts Gateway API plugin (ADR-034). Internal services (payment-svc, notification-svc) use a replica-based canary (no traffic router).
- **Why:** Automatic, metric-driven rollback; integrates with Argo CD; exact traffic percentages instead of pod-count approximations.
- **Consequences:** Business services use `Rollout` instead of `Deployment`, with a stable and a canary `Service` each; analysis templates must be maintained; Argo CD must ignore the `HTTPRoute` backend weights that Rollouts changes (`ignoreDifferences`), otherwise self-heal fights the canary.
