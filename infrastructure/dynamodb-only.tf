# DynamoDB Tables for ZippyGo v2 Multi-Room Support
# This file creates only the DynamoDB tables needed for v2

terraform {
  required_version = ">= 1.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "us-east-1"
}

# DynamoDB Tables for Multi-Room Support
resource "aws_dynamodb_table" "sessions" {
  name           = "zippygo_v2_sessions"
  billing_mode   = "PAY_PER_REQUEST"  # Cost optimization - pay per request
  hash_key       = "session_id"
  
  attribute {
    name = "session_id"
    type = "S"
  }
  
  attribute {
    name = "room_name" 
    type = "S"
  }
  
  attribute {
    name = "device_id"
    type = "S"
  }
  
  global_secondary_index {
    name     = "room-index"
    hash_key = "room_name"
    projection_type = "ALL"
  }
  
  global_secondary_index {
    name     = "device-index"
    hash_key = "device_id"
    projection_type = "ALL"
  }
  
  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
  
  point_in_time_recovery {
    enabled = false  # Cost optimization
  }
  
  tags = {
    Environment = "production"
    Version     = "v2"
    CostCenter  = "voice-agent"
    AutoShutdown = "enabled"
  }
}

resource "aws_dynamodb_table" "responses" {
  name         = "zippygo_v2_responses"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "session_id"
  range_key    = "timestamp"
  
  attribute {
    name = "session_id"
    type = "S"
  }
  
  attribute {
    name = "timestamp"
    type = "N"
  }
  
  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
  
  point_in_time_recovery {
    enabled = false  # Cost optimization
  }
  
  tags = {
    Environment = "production"
    Version     = "v2"
    Purpose     = "conversation-history"
  }
}

resource "aws_dynamodb_table" "user_details" {
  name         = "zippygo_v2_user_details"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "session_id"
  
  attribute {
    name = "session_id"
    type = "S"
  }
  
  attribute {
    name = "email"
    type = "S"
  }
  
  global_secondary_index {
    name     = "email-index"
    hash_key = "email"
    projection_type = "KEYS_ONLY"  # Cost optimization
  }
  
  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
  
  tags = {
    Environment = "production"
    Version     = "v2"
    DataClass   = "PII"  # For compliance tracking
  }
}

resource "aws_dynamodb_table" "bookings" {
  name         = "zippygo_v2_bookings"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "booking_reference"
  
  attribute {
    name = "booking_reference"
    type = "S"
  }
  
  attribute {
    name = "session_id"
    type = "S"
  }
  
  global_secondary_index {
    name     = "session-index"
    hash_key = "session_id"
    projection_type = "ALL"
  }
  
  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
  
  tags = {
    Environment = "production"
    Version     = "v2"
    DataClass   = "booking-data"
  }
}

# Outputs
output "dynamodb_tables" {
  description = "DynamoDB tables created for v2"
  value = {
    sessions_table = aws_dynamodb_table.sessions.name
    responses_table = aws_dynamodb_table.responses.name
    user_details_table = aws_dynamodb_table.user_details.name
    bookings_table = aws_dynamodb_table.bookings.name
  }
}

output "deployment_status" {
  description = "v2 DynamoDB deployment status"
  value = "DynamoDB tables successfully created for ZippyGo v2 multi-room architecture"
}