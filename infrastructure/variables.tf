# ZippyGo Voice Agent Infrastructure - Variables

variable "aws_region" {
  description = "AWS region for deployment"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Environment name"
  type        = string
  default     = "production"
}

variable "project_name" {
  description = "Project name prefix"
  type        = string
  default     = "zippygo"
}

variable "domain_name" {
  description = "Base domain name"
  type        = string
  default     = "zippygo.ai"
}

variable "livekit_subdomain" {
  description = "LiveKit server subdomain"
  type        = string
  default     = "livekit"
}

variable "api_subdomain" {
  description = "Voice agent API subdomain"
  type        = string
  default     = "api"
}

# VPC Configuration
variable "vpc_cidr" {
  description = "CIDR block for VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "public_subnet_cidrs" {
  description = "CIDR blocks for public subnets"
  type        = list(string)
  default     = ["10.0.1.0/24", "10.0.2.0/24"]
}

variable "private_subnet_cidrs" {
  description = "CIDR blocks for private subnets"
  type        = list(string)
  default     = ["10.0.3.0/24", "10.0.4.0/24"]
}

# ECS Configuration
variable "livekit_cpu" {
  description = "CPU units for LiveKit server"
  type        = number
  default     = 2048
}

variable "livekit_memory" {
  description = "Memory for LiveKit server"
  type        = number
  default     = 4096
}

variable "voice_agent_cpu" {
  description = "CPU units for voice agent"
  type        = number
  default     = 1024
}

variable "voice_agent_memory" {
  description = "Memory for voice agent"
  type        = number
  default     = 2048
}

# v2 Multi-room scaling configuration
variable "voice_agent_desired_count" {
  description = "Desired number of voice agent tasks"
  type        = number
  default     = 2
}

variable "voice_agent_min_capacity" {
  description = "Minimum number of voice agent tasks"
  type        = number
  default     = 1
}

variable "voice_agent_max_capacity" {
  description = "Maximum number of voice agent tasks"
  type        = number
  default     = 10
}

# v2 Multi-room Configuration
variable "voice_agent_v2_cpu" {
  description = "CPU units for v2 voice agent (increased for multi-room)"
  type        = number
  default     = 2048
}

variable "voice_agent_v2_memory" {
  description = "Memory for v2 voice agent (increased for multi-room)"
  type        = number
  default     = 4096
}

variable "max_concurrent_rooms" {
  description = "Maximum concurrent rooms per agent instance"
  type        = number
  default     = 50
}

variable "enable_token_tracking" {
  description = "Enable token usage tracking (additional cost)"
  type        = bool
  default     = false
}

# Notification Configuration
variable "admin_email" {
  description = "Admin email for alerts and notifications"
  type        = string
  default     = ""
}

variable "admin_phone" {
  description = "Admin phone number for critical SMS alerts"
  type        = string
  default     = ""
}

# Secrets
variable "livekit_server_secret_name" {
  description = "AWS Secrets Manager secret name for LiveKit server"
  type        = string
  default     = "zippygo_livekit_server_config"
}

variable "voice_agent_secret_name" {
  description = "AWS Secrets Manager secret name for voice agent"
  type        = string
  default     = "zippygo_voice_agent_credentials"
}

variable "jwt_secret_name" {
  description = "AWS Secrets Manager secret name for JWT configuration"
  type        = string
  default     = "zippygo_jwt_config"
}