# CloudWatch watchdog for the PROD server (#661178, ADR-022, ADR-064).
#
# Prometheus runs on the server, so it cannot report the server itself being
# down. These two alarms live in AWS, outside the server, and look at the EC2
# status checks, which AWS measures every minute for free:
#
#   - system check   = AWS's side (host hardware, power, network): the fix is
#                      to move the server to a healthy host, the "recover" action.
#   - instance check = our side (kernel hang, out of memory, no network inside
#                      the OS): the fix is a reboot.
#
# AWS accepts "recover" only on the system check, which is why there are two
# alarms. Both email the alerts topic (alerts.tf) when they fire and when they
# go back to OK. The EC2 actions run as the account's service-linked role
# AWSServiceRoleForCloudWatchEvents, so this stack needs no role for them.

locals {
  # The ARNs CloudWatch uses for its built-in EC2 actions.
  recover_action = "arn:aws:automate:${local.region}:ec2:recover"
  reboot_action  = "arn:aws:automate:${local.region}:ec2:reboot"
}

resource "aws_cloudwatch_metric_alarm" "system_check" {
  alarm_name        = "${local.prefix}-alarm-ec2-system"
  alarm_description = "PROD server failed the AWS system status check for 2 minutes: recover it to a healthy host and email the alerts topic. Runbook: https://github.com/fahimS19/matinee/blob/main/docs/06-runbook.md#713-ec2-system-check-alarm"

  namespace   = "AWS/EC2"
  metric_name = "StatusCheckFailed_System"
  dimensions  = { InstanceId = aws_instance.app.id }

  statistic           = "Maximum"
  period              = 60 # status checks are reported every minute
  evaluation_periods  = 2
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = 1

  # The server is stopped every night and at the weekend (ADR-056) and then
  # sends no status checks. "notBreaching" keeps the alarm OK during those
  # hours, so no "OK" email comes every morning at 09:00.
  treat_missing_data = "notBreaching"

  alarm_actions = [local.recover_action, aws_sns_topic.alerts.arn]
  ok_actions    = [aws_sns_topic.alerts.arn]

  tags = { Name = "${local.prefix}-alarm-ec2-system" }
}

resource "aws_cloudwatch_metric_alarm" "instance_check" {
  alarm_name        = "${local.prefix}-alarm-ec2-instance"
  alarm_description = "PROD server failed the instance status check for 3 minutes: reboot it and email the alerts topic. Runbook: https://github.com/fahimS19/matinee/blob/main/docs/06-runbook.md#714-ec2-instance-check-alarm"

  namespace   = "AWS/EC2"
  metric_name = "StatusCheckFailed_Instance"
  dimensions  = { InstanceId = aws_instance.app.id }

  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 3 # one minute longer than the system check: a reboot is not free
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = 1
  treat_missing_data  = "notBreaching"

  alarm_actions = [local.reboot_action, aws_sns_topic.alerts.arn]
  ok_actions    = [aws_sns_topic.alerts.arn]

  tags = { Name = "${local.prefix}-alarm-ec2-instance" }
}
