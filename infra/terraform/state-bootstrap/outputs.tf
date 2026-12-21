output "bucket_names" {
  description = "The state and data-raw bucket names."
  value       = sort([for b in aws_s3_bucket.this : b.id])
}

output "backup_bucket_name" {
  description = "The bucket the backup CronJob writes the daily dumps to."
  value       = aws_s3_bucket.backup.id
}
