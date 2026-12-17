# ADR-021 Observability: Prometheus stack + Fluent Bit → CloudWatch

- **Problem:** See every service's health, measure an SLO, keep logs — within ~700 MiB.
- **Options:** kube-prometheus-stack + Loki; Prometheus + CloudWatch Logs; CloudWatch only.
- **Decision:** kube-prometheus-stack trimmed (3-day retention), Grafana, Alertmanager; Fluent Bit → CloudWatch Logs (7 days) in PROD; SLO rules generated with Sloth CLI.
- **Why:** Prometheus is needed for canary analysis and SLOs; shipping logs off the node saves RAM and survives node loss; 7-day retention matches the AWS guideline.
- **Consequences:** Logs searched in CloudWatch, metrics in Grafana.
- **Note:** Where Grafana runs is replaced by ADR-044 (on the laptop, not in the clusters).
- **Note:** kube-prometheus-stack is replaced by the plain `prometheus` chart in ADR-060 (17 Dec, PROD memory).
