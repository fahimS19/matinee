# ADR-030 Admin UIs private, reached by SSM port forwarding

- **Problem:** Argo CD, Grafana and Prometheus must not be public in PROD.
- **Options:** Public with login; IP allow-list; SSM port forwarding.
- **Decision:** No ingress for admin UIs in PROD; access via `aws ssm start-session` port forwarding to the node.
- **Why:** Nothing public that doesn't need to be; no extra ports.
- **Consequences:** Demo needs a prepared port-forward command (in the runbook).
