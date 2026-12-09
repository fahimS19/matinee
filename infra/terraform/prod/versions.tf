terraform {
  required_version = "~> 1.16"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }

  # State in the bucket made by state-bootstrap. use_lockfile writes a
  # .tflock object next to the state while a command runs (no DynamoDB table).
  # A backend block cannot use variables, so the values are written out.
  backend "s3" {
    bucket       = "trainee-30246-matinee-s3-iac-state"
    key          = "prod/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}
