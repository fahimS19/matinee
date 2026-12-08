terraform {
  required_version = "~> 1.16"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }

  # No backend block: this stack creates the state bucket, so its own state
  # stays local (terraform.tfstate on the laptop, git-ignored).
}
