provider "aws" {
  region = "us-east-1"

  # Four of the five required tags; Name is set per resource below.
  default_tags {
    tags = {
      Owner       = "trainee-30246"
      Project     = "matinee"
      Environment = "prod"
      CostCenter  = "bjit-academy-ysd6-devops-cloud-final-project"
    }
  }
}

locals {
  # iac-state: Terraform state of the prod stack.
  # data-raw: daily CSV exports for Databricks; never edited or deleted.
  # Both live here, outside prod, so destroying prod never touches them.
  buckets = toset([
    "trainee-30246-matinee-s3-iac-state",
    "trainee-30246-matinee-s3-data-raw",
  ])
}

resource "aws_s3_bucket" "this" {
  for_each = local.buckets

  bucket = each.key
  tags   = { Name = each.key }

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_versioning" "this" {
  for_each = aws_s3_bucket.this

  bucket = each.value.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "this" {
  for_each = aws_s3_bucket.this

  bucket = each.value.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "this" {
  for_each = aws_s3_bucket.this

  bucket                  = each.value.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
