# SSM parameters for the PROD secrets (ADR-020): External Secrets Operator
# copies them into Kubernetes Secrets. Terraform creates each one with the
# placeholder "change-me"; the real value is set outside Git with
# `aws ssm put-parameter --overwrite` and ignore_changes keeps Terraform from
# putting the placeholder back. So no real secret is in the code or the state.
locals {
  ssm_secrets = toset([
    # PostgreSQL (Secret postgres-passwords)
    "postgres-password",
    "user-svc-db-password",
    "booking-svc-db-password",
    "payment-svc-db-password",
    "etl-reader-db-password",
    # MongoDB (Secret mongo-passwords)
    "mongo-root-password",
    "catalog-svc-db-password",
    # Redis and RabbitMQ
    "redis-password",
    "rabbitmq-password",
    # user-svc JWT key pair (PEM)
    "jwt-private-key",
    "jwt-public-key",
    # data-export job, read through role-export (ADR-031)
    "databricks-token",
    # SSH deploy key (read-only) with which PROD Argo CD reads the private
    # GitHub repo; the first-boot script copies it into Argo CD (ADR-051)
    "github-deploy-key-argocd",
  ])
}

resource "aws_ssm_parameter" "secret" {
  for_each = local.ssm_secrets

  name  = "/trainee-30246/matinee/${each.key}"
  type  = "SecureString" # encrypted with the AWS-managed key alias/aws/ssm
  value = "change-me"

  tags = {
    Name = "/trainee-30246/matinee/${each.key}"
  }

  lifecycle {
    ignore_changes = [value]
  }
}
