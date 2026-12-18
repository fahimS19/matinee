# SNS topic for the alerts (#661176, ADR-022, ADR-062).
#
# Alertmanager in PROD publishes to it as role-ec2 (iam.tf already allows
# sns:Publish on this ARN); the CloudWatch watchdog alarms (watchdog.tf,
# #661178) publish to it too. Each subscriber gets the message by email.
#
# Not encrypted with KMS on purpose: the AWS-managed SNS key does not let
# CloudWatch alarms publish, and a customer key costs $1 a month.

variable "alert_email" {
  description = "Address that receives the alerts. Set it in terraform.tfvars (Git ignores *.tfvars), so no address is committed."
  type        = string
}

resource "aws_sns_topic" "alerts" {
  name = "${local.prefix}-sns-alerts"

  tags = { Name = "${local.prefix}-sns-alerts" }
}

# An email subscription stays "PendingConfirmation" until the link in the
# AWS confirmation email is clicked; only then are alerts delivered.
# Terraform cannot delete a pending subscription; it only forgets it.
resource "aws_sns_topic_subscription" "alerts_email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}
