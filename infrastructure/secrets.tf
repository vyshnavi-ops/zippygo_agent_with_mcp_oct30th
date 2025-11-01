# ZippyGo Voice Agent Infrastructure - AWS Secrets Manager

# Data sources for existing secrets (created manually before Terraform)
data "aws_secretsmanager_secret" "zippygo_livekit_server_config" {
  name = var.livekit_server_secret_name
}

data "aws_secretsmanager_secret" "zippygo_voice_agent_credentials" {
  name = var.voice_agent_secret_name
}

data "aws_secretsmanager_secret" "zippygo_jwt_config" {
  name = var.jwt_secret_name
}

# IAM role for ECS tasks to access secrets
resource "aws_iam_role" "zippygo_ecs_task_role" {
  name = "${var.project_name}_ecs_task_role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "ecs-tasks.amazonaws.com"
        }
      }
    ]
  })

  tags = {
    Name = "${var.project_name}_ecs_task_role"
  }
}

# IAM policy for accessing secrets
resource "aws_iam_policy" "zippygo_secrets_policy" {
  name        = "${var.project_name}_secrets_policy"
  description = "Policy for accessing ZippyGo secrets"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue"
        ]
        Resource = [
          data.aws_secretsmanager_secret.zippygo_livekit_server_config.arn,
          data.aws_secretsmanager_secret.zippygo_voice_agent_credentials.arn,
          data.aws_secretsmanager_secret.zippygo_jwt_config.arn
        ]
      }
    ]
  })
}

# v2 DynamoDB policy for multi-room architecture
resource "aws_iam_policy" "zippygo_dynamodb_policy" {
  name        = "${var.project_name}_dynamodb_policy"
  description = "Policy for accessing ZippyGo v2 DynamoDB tables"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem",
          "dynamodb:PutItem",
          "dynamodb:UpdateItem",
          "dynamodb:DeleteItem",
          "dynamodb:Query",
          "dynamodb:Scan",
          "dynamodb:BatchGetItem",
          "dynamodb:BatchWriteItem",
          "dynamodb:DescribeTable",
          "dynamodb:CreateTable",
          "dynamodb:DescribeTimeToLive",
          "dynamodb:PutTimeToLive"
        ]
        Resource = [
          "arn:aws:dynamodb:${var.aws_region}:*:table/zippygo_v2_*",
          "arn:aws:dynamodb:${var.aws_region}:*:table/zippygo_v2_*/index/*"
        ]
      }
    ]
  })
}

# Attach policies to task role
resource "aws_iam_role_policy_attachment" "zippygo_secrets_policy_attachment" {
  role       = aws_iam_role.zippygo_ecs_task_role.name
  policy_arn = aws_iam_policy.zippygo_secrets_policy.arn
}

# Attach DynamoDB policy to task role for v2 multi-room architecture
resource "aws_iam_role_policy_attachment" "zippygo_dynamodb_policy_attachment" {
  role       = aws_iam_role.zippygo_ecs_task_role.name
  policy_arn = aws_iam_policy.zippygo_dynamodb_policy.arn
}

# IAM role for ECS task execution
resource "aws_iam_role" "zippygo_ecs_execution_role" {
  name = "${var.project_name}_ecs_execution_role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "ecs-tasks.amazonaws.com"
        }
      }
    ]
  })

  tags = {
    Name = "${var.project_name}_ecs_execution_role"
  }
}

# Attach AWS managed policy for ECS task execution
resource "aws_iam_role_policy_attachment" "zippygo_ecs_execution_policy" {
  role       = aws_iam_role.zippygo_ecs_execution_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

# Additional policy for ECS execution role to access secrets
resource "aws_iam_role_policy_attachment" "zippygo_ecs_execution_secrets_policy" {
  role       = aws_iam_role.zippygo_ecs_execution_role.name
  policy_arn = aws_iam_policy.zippygo_secrets_policy.arn
}

# v2 Enhanced secrets for multi-room architecture
resource "aws_secretsmanager_secret" "livekit_keys" {
  name        = "${var.project_name}/livekit_keys"
  description = "LiveKit API keys for v2 multi-room architecture"
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    Service     = "livekit"
  }
}

resource "aws_secretsmanager_secret" "api_keys" {
  name        = "${var.project_name}/api_keys"
  description = "External API keys for Duffel, OpenAI, NMI, etc."
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    Service     = "external-apis"
  }
}

# Example secret values (to be updated manually or via CI/CD)
resource "aws_secretsmanager_secret_version" "livekit_keys_example" {
  secret_id = aws_secretsmanager_secret.livekit_keys.id
  secret_string = jsonencode({
    api_key    = "your-livekit-api-key"
    api_secret = "your-livekit-api-secret"
  })
  
  lifecycle {
    ignore_changes = [secret_string]
  }
}

resource "aws_secretsmanager_secret_version" "api_keys_example" {
  secret_id = aws_secretsmanager_secret.api_keys.id
  secret_string = jsonencode({
    openai_key = "your-openai-api-key"
    duffel_key = "your-duffel-api-key"
    nmi_key    = "your-nmi-api-key"
  })
  
  lifecycle {
    ignore_changes = [secret_string]
  }
}

# Update IAM policy to include new secrets
resource "aws_iam_policy" "zippygo_secrets_policy_v2" {
  name        = "${var.project_name}_secrets_policy_v2"
  description = "Enhanced policy for accessing ZippyGo v2 secrets"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue"
        ]
        Resource = [
          data.aws_secretsmanager_secret.zippygo_livekit_server_config.arn,
          data.aws_secretsmanager_secret.zippygo_voice_agent_credentials.arn,
          data.aws_secretsmanager_secret.zippygo_jwt_config.arn,
          aws_secretsmanager_secret.livekit_keys.arn,
          aws_secretsmanager_secret.api_keys.arn
        ]
      }
    ]
  })
}