# CloudWatch log groups for the PROD containers (#661174, ADR-059). Fluent Bit
# (deploy/platform/fluent-bit) writes each container's lines to the group of the
# same name; it does not create groups, so the 7-day retention is always set here.
# role-ec2 may write to /trainee-30246/matinee/* (iam.tf).

locals {
  # One group per component, named after its container. "fluent-bit" is the
  # fallback group for a line whose container name Fluent Bit could not read.
  log_groups = toset([
    "frontend",
    "user-svc",
    "catalog-svc",
    "booking-svc",
    "payment-svc",
    "notification-svc",
    "fluent-bit",
  ])
}

resource "aws_cloudwatch_log_group" "app" {
  for_each = local.log_groups

  name              = "/trainee-30246/matinee/${each.key}"
  retention_in_days = 7

  tags = { Name = "${local.prefix}-logs-${each.key}" }
}
