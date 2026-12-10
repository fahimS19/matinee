# CI user for Jenkins on the DEV VM (ADR-049): it can only log in to ECR and
# push/pull the matinee images. Jenkins runs on a laptop VM with no AWS
# identity of its own, so it needs an access key; this user's key can do far
# less than the engineer's.
#
# The academy policy lets us create users named trainee-30246-* only with the
# boundary and our Owner tag in the create call (ACCESS policy,
# CreateTeamRolesAndUsersWithBoundary). The boundary's own ECR list is the
# upper limit, so the policy below asks only for actions it allows.
#
# The access key is NOT made here: an aws_iam_access_key resource would store
# the secret in the Terraform state. It is created by hand with
# `aws iam create-access-key` and goes straight to the DEV VM (ci/jenkins/README.md).

resource "aws_iam_user" "ci" {
  name                 = "${local.prefix}-user-ci"
  permissions_boundary = local.boundary_arn

  tags = { Name = "${local.prefix}-user-ci" }
}

resource "aws_iam_user_policy" "ci" {
  name = "${local.prefix}-policy-ci"
  user = aws_iam_user.ci.name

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
        Sid    = "EcrPushPull"
        Effect = "Allow"
        Action = [
          # push
          "ecr:BatchCheckLayerAvailability",
          "ecr:InitiateLayerUpload",
          "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload",
          "ecr:PutImage",
          # pull (DEV pull secret) and "does this tag exist already?"
          "ecr:BatchGetImage",
          "ecr:GetDownloadUrlForLayer",
          "ecr:DescribeImages",
        ]
        Resource = local.ecr_repos_arn
      },
    ]
  })
}
