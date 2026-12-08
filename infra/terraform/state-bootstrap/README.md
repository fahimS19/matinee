# state-bootstrap

Creates the two S3 buckets that must outlive the `prod` stack (ADR-029):

| Bucket | Holds |
|---|---|
| `trainee-30246-matinee-s3-iac-state` | Terraform state of `prod` (S3 backend, `use_lockfile = true`) |
| `trainee-30246-matinee-s3-data-raw` | daily CSV exports for Databricks, `<entity>/date=YYYY-MM-DD/`; never edited or deleted |

Each bucket has versioning on, SSE-S3 (AES256) encryption and all four public-access blocks on. The 5 tags come from the provider's `default_tags`, plus `Name`. `prevent_destroy` stops a `terraform destroy` from removing them.

## Run

```sh
terraform init
terraform plan -out tfplan
terraform apply tfplan
```

Run it once. A second `plan` shows no changes.

## State

This stack cannot keep its state in the bucket it creates, so `terraform.tfstate` stays on the engineer's laptop (git-ignored). If it is lost, nothing in AWS changes. To rebuild it, run `terraform import` for each resource, using the bucket name as the ID, for example:

```sh
terraform import 'aws_s3_bucket.this["trainee-30246-matinee-s3-iac-state"]' trainee-30246-matinee-s3-iac-state
```

## Check

```sh
aws s3api get-bucket-tagging --bucket trainee-30246-matinee-s3-iac-state
aws s3api get-bucket-versioning --bucket trainee-30246-matinee-s3-iac-state
aws s3api get-bucket-encryption --bucket trainee-30246-matinee-s3-iac-state
aws s3api get-public-access-block --bucket trainee-30246-matinee-s3-iac-state
```
