# IAM roles of the PROD server (ARCHITECTURE.md §11).
#
# Every role gets the academy boundary and our Owner tag in the CreateRole call,
# otherwise the academy policy refuses to create it (ADR-048). The boundary is
# also an upper limit: a role can never do more than the boundary lists, so
# the policies below ask only for actions the boundary allows.
#
# role-ci is not here: Jenkins gets a CI user instead (ADR-049, #661152).
# The scheduler role gets start/stop only: the boundary has no
# ec2:CreateSnapshot, so there is no snapshot schedule (ADR-049).

locals {
  boundary_arn = "arn:aws:iam::${local.account_id}:policy/BJIT-ACADEMY-YSD6-DEVOPS-CLOUD-TRAINEES-BOUNDARY"

  # ARNs the policies point at. Some of these resources come later
  # (backup bucket, SNS topic, ECR repositories); an ARN can name them now.
  ecr_repos_arn   = "arn:aws:ecr:${local.region}:${local.account_id}:repository/${local.prefix}-ecr-*"
  parameters_arn  = "arn:aws:ssm:${local.region}:${local.account_id}:parameter/trainee-30246/matinee/*"
  log_groups_arn  = "arn:aws:logs:${local.region}:${local.account_id}:log-group:/trainee-30246/matinee/*"
  alerts_arn      = "arn:aws:sns:${local.region}:${local.account_id}:${local.prefix}-sns-alerts"
  backup_bucket   = "arn:aws:s3:::${local.prefix}-s3-backup"
  data_raw_bucket = "arn:aws:s3:::${local.prefix}-s3-data-raw"
}

# --- role-ec2: the server itself, used by k3s and every pod through IMDS ----

resource "aws_iam_role" "ec2" {
  name                 = "${local.prefix}-role-ec2"
  description          = "Matinee PROD server: ECR pull, SSM read, logs, alerts, backups, Session Manager"
  permissions_boundary = local.boundary_arn

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })

  tags = { Name = "${local.prefix}-role-ec2" }
}

resource "aws_iam_role_policy" "ec2" {
  name = "${local.prefix}-policy-ec2"
  role = aws_iam_role.ec2.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "EcrLogin"
        Effect   = "Allow"
        Action   = "ecr:GetAuthorizationToken"
        Resource = "*" # this action has no resource of its own
      },
      {
        Sid    = "EcrPull"
        Effect = "Allow"
        Action = [
          "ecr:BatchGetImage",
          "ecr:GetDownloadUrlForLayer",
          "ecr:BatchCheckLayerAvailability",
        ]
        Resource = local.ecr_repos_arn
      },
      {
        Sid    = "ReadParameters" # External Secrets Operator
        Effect = "Allow"
        Action = [
          "ssm:GetParameter",
          "ssm:GetParameters",
          "ssm:GetParametersByPath",
        ]
        Resource = local.parameters_arn
      },
      {
        Sid    = "WriteLogs"
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents",
          "logs:DescribeLogStreams",
        ]
        Resource = [local.log_groups_arn, "${local.log_groups_arn}:log-stream:*"]
      },
      {
        Sid      = "PublishAlerts" # Alertmanager
        Effect   = "Allow"
        Action   = "sns:Publish"
        Resource = local.alerts_arn
      },
      {
        Sid      = "WriteBackups" # pg_dump / mongodump CronJobs
        Effect   = "Allow"
        Action   = ["s3:PutObject", "s3:GetObject", "s3:ListBucket"]
        Resource = [local.backup_bucket, "${local.backup_bucket}/*"]
      },
      {
        # What the SSM agent needs for Session Manager (shell and port
        # forwarding); the same actions the boundary lists.
        Sid    = "SessionManager"
        Effect = "Allow"
        Action = [
          "ssm:UpdateInstanceInformation",
          "ssmmessages:CreateControlChannel",
          "ssmmessages:CreateDataChannel",
          "ssmmessages:OpenControlChannel",
          "ssmmessages:OpenDataChannel",
          "ec2messages:*",
        ]
        Resource = "*" # these actions have no resource of their own
      },
      {
        Sid      = "BecomeExportRole" # only the export job uses role-export (ADR-031)
        Effect   = "Allow"
        Action   = "sts:AssumeRole"
        Resource = aws_iam_role.export.arn
      },
    ]
  })
}

# An instance takes a role through an instance profile. The profile is its own
# resource type, so it gets its own name: -profile-ec2 (Checkpoint 2 review).
resource "aws_iam_instance_profile" "ec2" {
  name = "${local.prefix}-profile-ec2"
  role = aws_iam_role.ec2.name

  tags = { Name = "${local.prefix}-profile-ec2" }
}

# --- role-export: the daily export job (ADR-031) -----------------------------

resource "aws_iam_role" "export" {
  name                 = "${local.prefix}-role-export"
  description          = "Matinee daily export: write data-raw, read the Databricks token"
  permissions_boundary = local.boundary_arn

  # Only the server's role may become this role. The account root is not
  # trusted, so nobody else in the account can assume it.
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { AWS = aws_iam_role.ec2.arn }
      Action    = "sts:AssumeRole"
    }]
  })

  tags = { Name = "${local.prefix}-role-export" }
}

resource "aws_iam_role_policy" "export" {
  name = "${local.prefix}-policy-export"
  role = aws_iam_role.export.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "WriteRawData"
        Effect   = "Allow"
        Action   = ["s3:PutObject", "s3:ListBucket"]
        Resource = [local.data_raw_bucket, "${local.data_raw_bucket}/*"]
      },
      {
        Sid      = "ReadDatabricksToken"
        Effect   = "Allow"
        Action   = "ssm:GetParameter"
        Resource = "arn:aws:ssm:${local.region}:${local.account_id}:parameter/trainee-30246/matinee/databricks-token"
      },
    ]
  })
}

# --- role-scheduler: EventBridge Scheduler starts and stops the server ------
# The schedules are in scheduler.tf (ADR-056). The boundary allows start/stop only
# on instances whose Owner tag matches this role's Owner tag.

resource "aws_iam_role" "scheduler" {
  name                 = "${local.prefix}-role-scheduler"
  description          = "EventBridge Scheduler: start and stop the Matinee PROD server"
  permissions_boundary = local.boundary_arn

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "scheduler.amazonaws.com" }
      Action    = "sts:AssumeRole"
      # Only schedules in our own account (stops the "confused deputy" case).
      Condition = { StringEquals = { "aws:SourceAccount" = local.account_id } }
    }]
  })

  tags = { Name = "${local.prefix}-role-scheduler" }
}

resource "aws_iam_role_policy" "scheduler" {
  name = "${local.prefix}-policy-scheduler"
  role = aws_iam_role.scheduler.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid      = "StartStopServer"
      Effect   = "Allow"
      Action   = ["ec2:StartInstances", "ec2:StopInstances"]
      Resource = aws_instance.app.arn
    }]
  })
}
