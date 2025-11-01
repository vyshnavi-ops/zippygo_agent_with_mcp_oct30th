# ZippyGo v2 DynamoDB Tables for Multi-Room Architecture
# Cost-optimized with TTL and proper indexing

# Sessions table for multi-room context isolation
resource "aws_dynamodb_table" "sessions" {
  name           = "${var.project_name}_v2_sessions"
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
    Environment = var.environment
    Version     = "v2"
    CostCenter  = "voice-agent"
    AutoShutdown = "enabled"
  }
}

# Responses table for conversation history
resource "aws_dynamodb_table" "responses" {
  name         = "${var.project_name}_v2_responses"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "session_id"
  range_key    = "timestamp"
  
  attribute {
    name = "session_id"
    type = "S"
  }
  
  attribute {
    name = "timestamp"
    type = "S"
  }
  
  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
  
  point_in_time_recovery {
    enabled = false  # Cost optimization
  }
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    Purpose     = "conversation-history"
  }
}

# User details table
resource "aws_dynamodb_table" "user_details" {
  name         = "${var.project_name}_v2_user_details"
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
    Environment = var.environment
    Version     = "v2"
    DataClass   = "PII"  # For compliance tracking
  }
}

# Bookings table
resource "aws_dynamodb_table" "bookings" {
  name         = "${var.project_name}_v2_bookings"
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
    Environment = var.environment
    Version     = "v2"
    DataClass   = "booking-data"
  }
}

# Optional: Token usage tracking table (disabled by default for cost optimization)
resource "aws_dynamodb_table" "token_usage" {
  count        = var.enable_token_tracking ? 1 : 0
  name         = "${var.project_name}_v2_token_usage"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "device_id"
  range_key    = "token_generated_at"
  
  attribute {
    name = "device_id"
    type = "S"
  }
  
  attribute {
    name = "token_generated_at"
    type = "S"
  }
  
  ttl {
    attribute_name = "ttl"
    enabled        = true
  }
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    Purpose     = "token-analytics"
  }
}