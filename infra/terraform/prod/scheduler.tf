# EventBridge Scheduler starts and stops the PROD server on working days (ADR-056).
# The schedules call the EC2 API directly ("universal target"), as role-scheduler,
# which may only start and stop this one instance (iam.tf).
#
# The times are variables so a test run can move them close to "now" with
# -var="start_cron=..." and go back to the defaults with a plain apply.

variable "start_cron" {
  description = "When the server starts (Asia/Dhaka)"
  type        = string
  default     = "cron(0 9 ? * MON-FRI *)"
}

variable "stop_cron" {
  description = "When the server stops (Asia/Dhaka)"
  type        = string
  default     = "cron(0 19 ? * MON-FRI *)"
}

# Schedules cannot carry tags; the group can, so the five tags live here.
resource "aws_scheduler_schedule_group" "main" {
  name = "${local.prefix}-schedgroup-main"

  tags = { Name = "${local.prefix}-schedgroup-main" }
}

resource "aws_scheduler_schedule" "start" {
  name                         = "${local.prefix}-sched-start"
  group_name                   = aws_scheduler_schedule_group.main.name
  description                  = "Start the Matinee PROD server on working days"
  schedule_expression          = var.start_cron
  schedule_expression_timezone = "Asia/Dhaka"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = "arn:aws:scheduler:::aws-sdk:ec2:startInstances"
    role_arn = aws_iam_role.scheduler.arn
    input    = jsonencode({ InstanceIds = [aws_instance.app.id] })

    # A failed call (e.g. a short EC2 API error) is retried twice within an hour.
    retry_policy {
      maximum_retry_attempts       = 2
      maximum_event_age_in_seconds = 3600
    }
  }
}

resource "aws_scheduler_schedule" "stop" {
  name                         = "${local.prefix}-sched-stop"
  group_name                   = aws_scheduler_schedule_group.main.name
  description                  = "Stop the Matinee PROD server after the working day"
  schedule_expression          = var.stop_cron
  schedule_expression_timezone = "Asia/Dhaka"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = "arn:aws:scheduler:::aws-sdk:ec2:stopInstances"
    role_arn = aws_iam_role.scheduler.arn
    input    = jsonencode({ InstanceIds = [aws_instance.app.id] })

    retry_policy {
      maximum_retry_attempts       = 2
      maximum_event_age_in_seconds = 3600
    }
  }
}
