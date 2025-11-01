# ZippyGo Voice Agent Infrastructure - Main Configuration
# Terraform provider and data sources

terraform {
  required_version = ">= 1.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

# Configure AWS Provider
provider "aws" {
  region = var.aws_region
  
  default_tags {
    tags = {
      Project     = "ZippyGo"
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}

# Data sources
data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

# Availability zones
data "aws_availability_zones" "available" {
  state = "available"
}

# Route53 hosted zone
data "aws_route53_zone" "zippygo" {
  name         = var.domain_name
  private_zone = false
}