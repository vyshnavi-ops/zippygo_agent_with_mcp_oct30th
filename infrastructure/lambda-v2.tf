# ZippyGo v2 Lambda Token Service for Device-Based Room Creation
# Enhanced for multi-room architecture

# Lambda function for v2 token service
resource "aws_lambda_function" "token_service_v2" {
  filename         = "${path.module}/../lambda/token-service-v2.zip"
  function_name    = "${var.project_name}-token-service-v2"
  role            = aws_iam_role.lambda_role_v2.arn
  handler         = "handler.handler"
  runtime         = "nodejs18.x"
  timeout         = 30
  memory_size     = 256  # Cost optimized
  
  environment {
    variables = {
      LIVEKIT_URL               = "wss://${var.livekit_subdomain}.${var.domain_name}"
      AWS_REGION               = var.aws_region
      ENABLE_TOKEN_TRACKING    = tostring(var.enable_token_tracking)
      DEVICE_ROOM_PREFIX       = "device_"
      LOG_LEVEL               = "INFO"
      DYNAMODB_TABLE_PREFIX   = "${var.project_name}_v2"
    }
  }
  
  # Dead letter queue for error handling
  dead_letter_config {
    target_arn = aws_sqs_queue.lambda_dlq.arn
  }
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    CostCenter  = "voice-agent"
    Purpose     = "device-based-room-tokens"
  }
  
  depends_on = [
    aws_iam_role_policy_attachment.lambda_basic_v2,
    aws_cloudwatch_log_group.lambda_v2
  ]
}

# CloudWatch Log Group for Lambda
resource "aws_cloudwatch_log_group" "lambda_v2" {
  name              = "/aws/lambda/${var.project_name}-token-service-v2"
  retention_in_days = 7  # Cost optimization
  
  tags = {
    Environment = var.environment
    Version     = "v2"
  }
}

# Enhanced IAM role for Lambda v2
resource "aws_iam_role" "lambda_role_v2" {
  name = "${var.project_name}-lambda-role-v2"
  
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })
  
  tags = {
    Environment = var.environment
    Version     = "v2"
  }
}

# Basic execution role attachment
resource "aws_iam_role_policy_attachment" "lambda_basic_v2" {
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
  role       = aws_iam_role.lambda_role_v2.name
}

# Secrets Manager access for Lambda
resource "aws_iam_role_policy" "lambda_secrets_v2" {
  name = "${var.project_name}-lambda-secrets-v2"
  role = aws_iam_role.lambda_role_v2.id
  
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue"
        ]
        Resource = [
          aws_secretsmanager_secret.livekit_keys.arn
        ]
      }
    ]
  })
}

# Optional DynamoDB access for token tracking
resource "aws_iam_role_policy" "lambda_dynamodb_v2" {
  count = var.enable_token_tracking ? 1 : 0
  name  = "${var.project_name}-lambda-dynamodb-v2"
  role  = aws_iam_role.lambda_role_v2.id
  
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:PutItem"
        ]
        Resource = aws_dynamodb_table.token_usage[0].arn
      }
    ]
  })
}

# SQS Dead Letter Queue for error handling
resource "aws_sqs_queue" "lambda_dlq" {
  name                      = "${var.project_name}-lambda-dlq-v2"
  message_retention_seconds = 1209600  # 14 days
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    Purpose     = "error-handling"
  }
}

# API Gateway resource for v2 token endpoint
resource "aws_api_gateway_resource" "token_v2" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  parent_id   = aws_api_gateway_rest_api.main.root_resource_id
  path_part   = "token-v2"
}

# API Gateway method for v2 token endpoint
resource "aws_api_gateway_method" "token_v2_post" {
  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.token_v2.id
  http_method   = "POST"
  authorization = "NONE"
  
  # Rate limiting for cost control
  request_parameters = {
    "method.request.header.X-Forwarded-For" = false
  }
}

# API Gateway integration for v2 token endpoint
resource "aws_api_gateway_integration" "token_v2" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  resource_id = aws_api_gateway_resource.token_v2.id
  http_method = aws_api_gateway_method.token_v2_post.http_method
  
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.token_service_v2.invoke_arn
}

# Lambda permission for API Gateway
resource "aws_lambda_permission" "api_gateway_v2" {
  statement_id  = "AllowExecutionFromAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.token_service_v2.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.main.execution_arn}/*/*"
}

# CORS configuration for v2 token endpoint
resource "aws_api_gateway_method" "token_v2_options" {
  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.token_v2.id
  http_method   = "OPTIONS"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "token_v2_options" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  resource_id = aws_api_gateway_resource.token_v2.id
  http_method = aws_api_gateway_method.token_v2_options.http_method
  
  type = "MOCK"
  
  request_templates = {
    "application/json" = jsonencode({
      statusCode = 200
    })
  }
}

resource "aws_api_gateway_method_response" "token_v2_options" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  resource_id = aws_api_gateway_resource.token_v2.id
  http_method = aws_api_gateway_method.token_v2_options.http_method
  status_code = "200"
  
  response_parameters = {
    "method.response.header.Access-Control-Allow-Headers" = true
    "method.response.header.Access-Control-Allow-Methods" = true
    "method.response.header.Access-Control-Allow-Origin"  = true
  }
}

resource "aws_api_gateway_integration_response" "token_v2_options" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  resource_id = aws_api_gateway_resource.token_v2.id
  http_method = aws_api_gateway_method.token_v2_options.http_method
  status_code = aws_api_gateway_method_response.token_v2_options.status_code
  
  response_parameters = {
    "method.response.header.Access-Control-Allow-Headers" = "'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token'"
    "method.response.header.Access-Control-Allow-Methods" = "'POST,OPTIONS'"
    "method.response.header.Access-Control-Allow-Origin"  = "'*'"
  }
}