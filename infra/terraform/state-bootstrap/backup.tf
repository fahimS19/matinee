# Backup bucket for the daily database dumps (ADR-023, ADR-049, ADR-070).
#
# It lives here and not in prod for the same reason as data-raw: the full
# rebuild drill destroys prod, and the dumps must still be there to restore.
#
# No versioning, unlike the two buckets in main.tf: every dump has its own
# dated key and is never overwritten, and without versions the 14-day
# expiration really deletes the object instead of leaving an old version.

resource "aws_s3_bucket" "backup" {
  bucket = "trainee-30246-matinee-s3-backup"
  tags   = { Name = "trainee-30246-matinee-s3-backup" }

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "backup" {
  bucket = aws_s3_bucket.backup.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "backup" {
  bucket                  = aws_s3_bucket.backup.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "backup" {
  bucket = aws_s3_bucket.backup.id

  rule {
    id     = "delete-after-14-days"
    status = "Enabled"
    filter {} # every object in the bucket

    expiration {
      days = 14
    }

    # A dump whose upload broke off leaves invisible parts that still cost.
    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}
