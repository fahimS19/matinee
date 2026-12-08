output "bucket_names" {
  description = "The state and data-raw bucket names."
  value       = sort([for b in aws_s3_bucket.this : b.id])
}
