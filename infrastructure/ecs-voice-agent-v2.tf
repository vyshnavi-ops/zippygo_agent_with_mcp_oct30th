# ZippyGo v2 Voice Agent ECS Configuration
# Enhanced for multi-room architecture with cost optimization

# ECR Repository for v2 voice agent
resource "aws_ecr_repository" "voice_agent_v2" {
  name                 = "${var.project_name}-voice-agent-v2"
  image_tag_mutability = "MUTABLE"
  
  image_scanning_configuration {
    scan_on_push = true
  }
  
  lifecycle_policy {
    policy = jsonencode({
      rules = [
        {
          rulePriority = 1
          description  = "Keep last 10 images"
          selection = {
            tagStatus     = "tagged"
            tagPrefixList = ["v2"]
            countType     = "imageCountMoreThan"
            countNumber   = 10
          }
          action = {
            type = "expire"
          }
        }
      ]
    })
  }
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    CostCenter  = "voice-agent"
  }
}

# Enhanced IAM Role for v2 with DynamoDB access
resource "aws_iam_role" "ecs_task_role_v2" {
  name = "${var.project_name}-ecs-task-role-v2"
  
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
    Environment = var.environment
    Version     = "v2"
  }
}

# Enhanced IAM Policy for v2 multi-room functionality
resource "aws_iam_role_policy" "ecs_task_policy_v2" {
  name = "${var.project_name}-ecs-task-policy-v2"
  role = aws_iam_role.ecs_task_role_v2.id
  
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:PutItem",
          "dynamodb:GetItem",
          "dynamodb:UpdateItem",
          "dynamodb:DeleteItem",
          "dynamodb:Query",
          "dynamodb:Scan",
          "dynamodb:BatchGetItem",
          "dynamodb:BatchWriteItem"
        ]
        Resource = [
          aws_dynamodb_table.sessions.arn,
          aws_dynamodb_table.responses.arn,
          aws_dynamodb_table.user_details.arn,
          aws_dynamodb_table.bookings.arn,
          "${aws_dynamodb_table.sessions.arn}/index/*",
          "${aws_dynamodb_table.user_details.arn}/index/*",
          "${aws_dynamodb_table.bookings.arn}/index/*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue"
        ]
        Resource = [
          aws_secretsmanager_secret.livekit_keys.arn,
          aws_secretsmanager_secret.api_keys.arn
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = "arn:aws:logs:${var.aws_region}:*:*"
      },
      {
        Effect = "Allow"
        Action = [
          "cloudwatch:PutMetricData"
        ]
        Resource = "*"
        Condition = {
          StringEquals = {
            "cloudwatch:namespace" = "ZippyGo/V2"
          }
        }
      }
    ]
  })
}

# CloudWatch Log Group for v2
resource "aws_cloudwatch_log_group" "voice_agent_v2" {
  name              = "/ecs/${var.project_name}-voice-agent-v2"
  retention_in_days = 7  # Cost optimization - short retention
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    CostCenter  = "voice-agent"
  }
}

# ECS Task Definition for v2 Multi-Room Agent
resource "aws_ecs_task_definition" "voice_agent_v2" {
  family                   = "${var.project_name}-voice-agent-v2"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = var.voice_agent_v2_cpu
  memory                   = var.voice_agent_v2_memory
  
  execution_role_arn = aws_iam_role.ecs_execution_role.arn
  task_role_arn      = aws_iam_role.ecs_task_role_v2.arn
  
  container_definitions = jsonencode([
    {
      name  = "voice-agent-v2"
      image = "${aws_ecr_repository.voice_agent_v2.repository_url}:latest"
      
      essential = true
      
      # Multi-room environment variables
      environment = [
        {
          name  = "MULTI_ROOM_MODE"
          value = "true"
        },
        {
          name  = "USE_DYNAMODB"
          value = "true"
        },
        {
          name  = "DYNAMODB_TABLE_PREFIX"
          value = "${var.project_name}_v2"
        },
        {
          name  = "MAX_CONCURRENT_ROOMS"
          value = tostring(var.max_concurrent_rooms)
        },
        {
          name  = "AWS_REGION"
          value = var.aws_region
        },
        {
          name  = "LIVEKIT_URL"
          value = "wss://${var.livekit_subdomain}.${var.domain_name}"
        },
        {
          name  = "FRAMEWORK_MODE"
          value = "livekit_agents"
        },
        {
          name  = "AUTO_SCALING_ENABLED"
          value = "true"
        },
        {
          name  = "LOG_LEVEL"
          value = "INFO"
        },
        {
          name  = "ENVIRONMENT"
          value = var.environment
        }
      ]
      
      secrets = [
        {
          name      = "LIVEKIT_API_KEY"
          valueFrom = "${aws_secretsmanager_secret.livekit_keys.arn}:api_key::"
        },
        {
          name      = "LIVEKIT_API_SECRET"
          valueFrom = "${aws_secretsmanager_secret.livekit_keys.arn}:api_secret::"
        },
        {
          name      = "OPENAI_API_KEY"
          valueFrom = "${aws_secretsmanager_secret.api_keys.arn}:openai_key::"
        },
        {
          name      = "DUFFEL_API_KEY"
          valueFrom = "${aws_secretsmanager_secret.api_keys.arn}:duffel_key::"
        },
        {
          name      = "NMI_API_KEY"
          valueFrom = "${aws_secretsmanager_secret.api_keys.arn}:nmi_key::"
        }
      ]
      
      portMappings = [
        {
          containerPort = 8080
          protocol      = "tcp"
        }
      ]
      
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.voice_agent_v2.name
          awslogs-region        = var.aws_region
          awslogs-stream-prefix = "ecs"
        }
      }
      
      healthCheck = {
        command = [
          "CMD-SHELL",
          "curl -f http://localhost:8080/health || exit 1"
        ]
        interval    = 30
        timeout     = 10
        retries     = 3
        startPeriod = 60
      }
      
      # Resource limits for cost optimization
      ulimits = [
        {
          name      = "nofile"
          softLimit = 65536
          hardLimit = 65536
        }
      ]
    }
  ])
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    CostCenter  = "voice-agent"
  }
}

# ECS Service for v2 with Auto-Scaling
resource "aws_ecs_service" "voice_agent_v2" {
  name            = "${var.project_name}_voice_agent_service_v2"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.voice_agent_v2.arn
  desired_count   = var.voice_agent_desired_count
  
  launch_type = "FARGATE"
  
  network_configuration {
    subnets          = aws_subnet.private[*].id
    security_groups  = [aws_security_group.voice_agent.id]
    assign_public_ip = false
  }
  
  load_balancer {
    target_group_arn = aws_lb_target_group.voice_agent.arn
    container_name   = "voice-agent-v2"
    container_port   = 8080
  }
  
  # Blue-green deployment for zero downtime
  deployment_configuration {
    maximum_percent         = 200
    minimum_healthy_percent = 100
    
    deployment_circuit_breaker {
      enable   = true
      rollback = true
    }
  }
  
  # Cost optimization - scale down during off-peak
  enable_execute_command = false  # Disable for cost optimization
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    CostCenter  = "voice-agent"
  }
  
  depends_on = [
    aws_dynamodb_table.sessions,
    aws_dynamodb_table.responses,
    aws_dynamodb_table.user_details,
    aws_dynamodb_table.bookings,
    aws_lb_listener.voice_agent
  ]
}

# Auto-Scaling Target for v2
resource "aws_appautoscaling_target" "voice_agent_v2" {
  max_capacity       = var.voice_agent_max_capacity
  min_capacity       = var.voice_agent_min_capacity
  resource_id        = "service/${aws_ecs_cluster.main.name}/${aws_ecs_service.voice_agent_v2.name}"
  scalable_dimension = "ecs:service:DesiredCount"
  service_namespace  = "ecs"
  
  depends_on = [aws_ecs_service.voice_agent_v2]
}

# CPU-based scaling policy
resource "aws_appautoscaling_policy" "voice_agent_scale_cpu" {
  name               = "${var.project_name}-voice-agent-v2-scale-cpu"
  policy_type        = "TargetTrackingScaling"
  resource_id        = aws_appautoscaling_target.voice_agent_v2.resource_id
  scalable_dimension = aws_appautoscaling_target.voice_agent_v2.scalable_dimension
  service_namespace  = aws_appautoscaling_target.voice_agent_v2.service_namespace
  
  target_tracking_scaling_policy_configuration {
    target_value       = 70.0  # More aggressive for cost optimization
    scale_in_cooldown  = 300   # 5 minutes
    scale_out_cooldown = 180   # 3 minutes - faster response
    
    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }
  }
}

# Memory-based scaling policy
resource "aws_appautoscaling_policy" "voice_agent_scale_memory" {
  name               = "${var.project_name}-voice-agent-v2-scale-memory"
  policy_type        = "TargetTrackingScaling"
  resource_id        = aws_appautoscaling_target.voice_agent_v2.resource_id
  scalable_dimension = aws_appautoscaling_target.voice_agent_v2.scalable_dimension
  service_namespace  = aws_appautoscaling_target.voice_agent_v2.service_namespace
  
  target_tracking_scaling_policy_configuration {
    target_value       = 80.0  # More aggressive for cost optimization
    scale_in_cooldown  = 300   # 5 minutes
    scale_out_cooldown = 180   # 3 minutes
    
    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageMemoryUtilization"
    }
  }
}