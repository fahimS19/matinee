# EventBridge Scheduler starts and stops the PROD server on working days (ADR-056).
# The schedules call the EC2 API directly ("universal target"), as role-scheduler,
# which may only start and stop this one instance (iam.tf).
#
# The times are variables so a test run can move them close to "now" with
# -var="start_cron=..." and go back to the defaults with a plain apply.

# The start lists the remaining working days of the project instead of
# MON-FRI, so a public holiday is simply not in the list (ADR-069):
# Mon 21 - Thu 24 Dec, Mon 28 - Tue 29 Dec 2026. Fri 25 Dec (Christmas) is a
# holiday, and after 29 Dec the server is destroyed. The stop stays MON-FRI:
# stopping a stopped server changes nothing, and it also stops a server that
# was started by hand on a day that is not in the list.
variable "start_cron" {
  description = "When the server starts (Asia/Dhaka)"
  type        = string
  default     = "cron(0 9 21-24,28-29 12 ? 2026)"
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
