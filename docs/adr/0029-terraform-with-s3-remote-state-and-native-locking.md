# ADR-029 Terraform with S3 remote state and native locking

- **Problem:** PROD infrastructure as code, rebuildable by someone else.
- **Options:** CloudFormation; Terraform local state; Terraform S3 state.
- **Decision:** Terraform; `state-bootstrap` stack creates `trainee-30246-matinee-s3-iac-state` (versioned, encrypted); `prod` stack uses the S3 backend with `use_lockfile = true`; provider `default_tags` sets the 5 tags.
- **Why:** Industry standard; state survives laptop loss; native S3 locking needs no DynamoDB.
- **Consequences:** State bucket is created by a tiny stack with local state first.
