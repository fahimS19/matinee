# ADR-022 Alerts by SNS email; CloudWatch watchdog for the server

- **Problem:** Alerts must reach a person; no paid third-party services; in-cluster alerting dies with the node.
- **Options:** Slack/Discord webhooks; SMTP; SNS.
- **Decision:** Alertmanager SNS receiver (instance role) → email. CloudWatch alarm on EC2 status checks with auto-recover → same topic. DEV → Mailpit.
- **Why:** SNS is an allowed AWS service; the CloudWatch alarm covers the "whole server down" case.
- **Consequences:** Email subscription must be confirmed once per rebuild.
- **Implemented by:** ADR-062 (#661176): rules, routing, credentials and the DEV receiver.
