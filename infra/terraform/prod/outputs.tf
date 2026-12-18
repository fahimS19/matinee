output "vpc_id" {
  description = "ID of trainee-30246-matinee-vpc-main."
  value       = aws_vpc.main.id
}

output "public_subnet_id" {
  description = "ID of trainee-30246-matinee-subnet-public-a (the server goes here)."
  value       = aws_subnet.public_a.id
}

output "app_security_group_id" {
  description = "ID of trainee-30246-matinee-sg-app."
  value       = aws_security_group.app.id
}

output "instance_id" {
  description = "ID of trainee-30246-matinee-ec2-app-01 (for SSM sessions). Its public IP changes on every start."
  value       = aws_instance.app.id
}

output "role_arns" {
  description = "ARNs of the roles (role-export: for the AssumeRole check, ADR-031)."
  value = {
    ec2       = aws_iam_role.ec2.arn
    export    = aws_iam_role.export.arn
    scheduler = aws_iam_role.scheduler.arn
  }
}

output "ecr_repository_urls" {
  description = "Push/pull URLs of the ECR repositories, by component."
  value       = { for k, r in aws_ecr_repository.app : k => r.repository_url }
}

output "ci_user_name" {
  description = "IAM user whose access key Jenkins uses to push images (ADR-049). The key is made by hand, not here."
  value       = aws_iam_user.ci.name
}

output "alerts_topic_arn" {
  description = "ARN of trainee-30246-matinee-sns-alerts (Alertmanager's SNS receiver, deploy/platform/monitoring/prometheus-values-prod.yaml)."
  value       = aws_sns_topic.alerts.arn
}

output "watchdog_alarm_names" {
  description = "Names of the CloudWatch watchdog alarms (watchdog.tf, ADR-064)."
  value       = [aws_cloudwatch_metric_alarm.system_check.alarm_name, aws_cloudwatch_metric_alarm.instance_check.alarm_name]
}
