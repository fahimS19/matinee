provider "aws" {
  region = local.region

  # Four of the five required tags; Name is set per resource.
  # The academy policies refuse to create a VPC, subnet, route table, internet
  # gateway, security group, endpoint, instance or volume unless the create
  # call itself carries Owner = our IAM user's Owner tag (ADR-048). The
  # provider sends these tags in that call.
  default_tags {
    tags = local.common_tags
  }
}

data "aws_caller_identity" "current" {}

locals {
  region     = "us-east-1"
  account_id = data.aws_caller_identity.current.account_id
  prefix     = "trainee-30246-matinee"

  common_tags = {
    Owner       = "trainee-30246"
    Project     = "matinee"
    Environment = "prod"
    CostCenter  = "bjit-academy-ysd6-devops-cloud-final-project"
  }

  vpc_cidr      = "10.19.0.0/16" # assigned by the academy
  public_subnet = "10.19.1.0/24"
  # us-east-1a offers t3a.medium (checked with describe-instance-type-offerings).
  zone = "us-east-1a"
}
