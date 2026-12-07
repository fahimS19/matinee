# ADR-032 AWS region: us-east-1

- **Problem:** One region for everything.
- **Options:** us-east-1 (N. Virginia); ap-southeast-1 (Singapore, lowest latency from Bangladesh); ap-south-1 (Mumbai).
- **Decision:** `us-east-1`, the region my AWS CLI is configured for.
- **Why:** Cheapest region (t3a.medium, EBS, IPv4) and every allowed service is available there. Latency from Bangladesh (~250 ms) is acceptable for a demo platform with no real customers.
- **Consequences:** Set once as the Terraform variable `region`; the CLI profile, Databricks and every document use the same region. S3 bucket names are global, so they must still be free.
