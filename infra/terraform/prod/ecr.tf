# One ECR repository per component (ARCHITECTURE §12). Tags are immutable:
# CI pushes <git-short-sha>, so an image tag always means the same image.
locals {
  ecr_components = toset([
    "frontend",
    "user-svc",
    "catalog-svc",
    "booking-svc",
    "payment-svc",
    "notification-svc",
    "data-export",
    "data-generator",
  ])
}

resource "aws_ecr_repository" "app" {
  for_each = local.ecr_components

  name                 = "${local.prefix}-ecr-${each.key}"
  image_tag_mutability = "IMMUTABLE"

  # The account's registry scanning setting (BASIC, no rules) takes precedence,
  # so ECR does not scan these images; Trivy in Jenkins does (ADR-075).
  image_scanning_configuration {
    scan_on_push = true
  }

  tags = {
    Name = "${local.prefix}-ecr-${each.key}"
  }
}
