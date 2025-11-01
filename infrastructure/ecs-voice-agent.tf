# ZippyGo Voice Agent Infrastructure - Voice Agent ECS Configuration

# ECR Repository for Voice Agent
resource "aws_ecr_repository" "zippygo_voice_agent" {
  name                 = "${var.project_name}_voice_agent"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  tags = {
    Name = "${var.project_name}_voice_agent_ecr"
  }
}

# ECR Lifecycle Policy
resource "aws_ecr_lifecycle_policy" "zippygo_voice_agent_policy" {
  repository = aws_ecr_repository.zippygo_voice_agent.name

  policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "Keep last 10 images"
        selection = {
          tagStatus     = "tagged"
          tagPrefixList = ["v"]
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

# CloudWatch Log Group for Voice Agent
resource "aws_cloudwatch_log_group" "zippygo_voice_agent" {
  name              = "/ecs/${var.project_name}_voice_agent"
  retention_in_days = 7

  tags = {
    Name = "${var.project_name}_voice_agent_logs"
  }
}

# ECS Task Definition for Voice Agent
resource "aws_ecs_task_definition" "zippygo_voice_agent" {
  family                   = "${var.project_name}_voice_agent"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = var.voice_agent_cpu
  memory                   = var.voice_agent_memory
  execution_role_arn       = aws_iam_role.zippygo_ecs_execution_role.arn
  task_role_arn            = aws_iam_role.zippygo_ecs_task_role.arn

  container_definitions = jsonencode([
    {
      name  = "voice-agent"
      image = "${aws_ecr_repository.zippygo_voice_agent.repository_url}:latest"
      
      essential = true
      
      portMappings = [
        {
          containerPort = 8000
          protocol      = "tcp"
        }
      ]
      
      # Environment variables from secrets
      secrets = [
        {
          name      = "OPENAI_API_KEY"
          valueFrom = "${data.aws_secretsmanager_secret.zippygo_voice_agent_credentials.arn}:OPENAI_API_KEY::"
        },
        {
          name      = "DUFFEL_API_KEY"
          valueFrom = "${data.aws_secretsmanager_secret.zippygo_voice_agent_credentials.arn}:DUFFEL_API_KEY::"
        },
        {
          name      = "NMI_API_KEY"
          valueFrom = "${data.aws_secretsmanager_secret.zippygo_voice_agent_credentials.arn}:NMI_API_KEY::"
        },
        {
          name      = "JWT_SECRET_KEY"
          valueFrom = "${data.aws_secretsmanager_secret.zippygo_jwt_config.arn}:JWT_SECRET_KEY::"
        },
        {
          name      = "LIVEKIT_API_KEY"
          valueFrom = "${data.aws_secretsmanager_secret.zippygo_livekit_server_config.arn}:LIVEKIT_KEY::"
        },
        {
          name      = "LIVEKIT_API_SECRET"
          valueFrom = "${data.aws_secretsmanager_secret.zippygo_livekit_server_config.arn}:LIVEKIT_SECRET::"
        }
      ]
      
      environment = [
        {
          name  = "LIVEKIT_URL"
          value = "wss://${var.livekit_subdomain}.${var.domain_name}"
        },
        {
          name  = "RUN_MODE"
          value = "agent"
        },
        {
          name  = "DUAL_OUTPUT_MODE"
          value = "livekit_data_channels"
        },
        {
          name  = "PRODUCTION"
          value = "true"
        },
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
          value = "zippygo_v2"
        },
        {
          name  = "AWS_REGION"
          value = var.aws_region
        },
        {
          name  = "MAX_CONCURRENT_ROOMS"
          value = "50"
        },
        {
          name  = "DEPLOYMENT_VERSION"
          value = "v2"
        },
        {
          name  = "PORT"
          value = "8000"
        }
      ]
      
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.zippygo_voice_agent.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "ecs"
        }
      }
      
      healthCheck = {
        command = ["CMD-SHELL", "curl -f http://localhost:8000/health || exit 1"]
        interval = 30
        timeout = 5
        retries = 3
        startPeriod = 60
      }
    }
  ])

  tags = {
    Name = "${var.project_name}_voice_agent_task_definition"
  }
}

# ECS Service for Voice Agent with v2 multi-room scaling
resource "aws_ecs_service" "zippygo_voice_agent" {
  name            = "${var.project_name}_voice_agent_service"
  cluster         = aws_ecs_cluster.zippygo_cluster.id
  task_definition = aws_ecs_task_definition.zippygo_voice_agent.arn
  desired_count   = var.voice_agent_desired_count
  launch_type     = "FARGATE"

  # Voice agent can use private subnets
  network_configuration {
    subnets         = aws_subnet.zippygo_private[*].id
    security_groups = [aws_security_group.zippygo_voice_agent.id]
    assign_public_ip = false
  }

  # Enable deployment configuration for zero-downtime deployments
  deployment_configuration {
    maximum_percent         = 200
    minimum_healthy_percent = 100
  }

  # Enable service discovery for multi-room coordination
  enable_execute_command = true

  depends_on = [
    aws_lb_listener.zippygo_https,
    aws_lb_listener_rule.zippygo_voice_agent_rule
  ]

  tags = {
    Name = "${var.project_name}_voice_agent_service"
    Version = "v2"
    Architecture = "multi-room"
  }
}

# Auto Scaling Target for v2 multi-room architecture
resource "aws_appautoscaling_target" "zippygo_voice_agent_target" {
  max_capacity       = var.voice_agent_max_capacity
  min_capacity       = var.voice_agent_min_capacity
  resource_id        = "service/${aws_ecs_cluster.zippygo_cluster.name}/${aws_ecs_service.zippygo_voice_agent.name}"
  scalable_dimension = "ecs:service:DesiredCount"
  service_namespace  = "ecs"
}

# Auto Scaling Policy based on CPU utilization
resource "aws_appautoscaling_policy" "zippygo_voice_agent_cpu_policy" {
  name               = "${var.project_name}_voice_agent_cpu_scaling"
  policy_type        = "TargetTrackingScaling"
  resource_id        = aws_appautoscaling_target.zippygo_voice_agent_target.resource_id
  scalable_dimension = aws_appautoscaling_target.zippygo_voice_agent_target.scalable_dimension
  service_namespace  = aws_appautoscaling_target.zippygo_voice_agent_target.service_namespace

  target_tracking_scaling_policy_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }
    target_value       = 70.0
    scale_in_cooldown  = 300
    scale_out_cooldown = 300
  }
}

# Auto Scaling Policy based on Memory utilization
resource "aws_appautoscaling_policy" "zippygo_voice_agent_memory_policy" {
  name               = "${var.project_name}_voice_agent_memory_scaling"
  policy_type        = "TargetTrackingScaling"
  resource_id        = aws_appautoscaling_target.zippygo_voice_agent_target.resource_id
  scalable_dimension = aws_appautoscaling_target.zippygo_voice_agent_target.scalable_dimension
  service_namespace  = aws_appautoscaling_target.zippygo_voice_agent_target.service_namespace

  target_tracking_scaling_policy_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageMemoryUtilization"
    }
    target_value       = 80.0
    scale_in_cooldown  = 300
    scale_out_cooldown = 300
  }
}