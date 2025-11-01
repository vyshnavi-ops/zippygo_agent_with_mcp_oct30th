# ZippyGo Voice Agent Infrastructure - LiveKit Server ECS Configuration

# ECR Repository for LiveKit Server
resource "aws_ecr_repository" "zippygo_livekit_server" {
  name                 = "${var.project_name}_livekit_server"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  tags = {
    Name = "${var.project_name}_livekit_server_ecr"
  }
}

# ECR Lifecycle Policy
resource "aws_ecr_lifecycle_policy" "zippygo_livekit_server_policy" {
  repository = aws_ecr_repository.zippygo_livekit_server.name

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

# ECS Cluster
resource "aws_ecs_cluster" "zippygo_cluster" {
  name = "${var.project_name}_cluster"

  setting {
    name  = "containerInsights"
    value = "enabled"
  }

  tags = {
    Name = "${var.project_name}_ecs_cluster"
  }
}

# CloudWatch Log Group for LiveKit Server
resource "aws_cloudwatch_log_group" "zippygo_livekit_server" {
  name              = "/ecs/${var.project_name}_livekit_server"
  retention_in_days = 7

  tags = {
    Name = "${var.project_name}_livekit_server_logs"
  }
}

# ECS Task Definition for LiveKit Server
resource "aws_ecs_task_definition" "zippygo_livekit_server" {
  family                   = "${var.project_name}_livekit_server"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = var.livekit_cpu
  memory                   = var.livekit_memory
  execution_role_arn       = aws_iam_role.zippygo_ecs_execution_role.arn
  task_role_arn            = aws_iam_role.zippygo_ecs_task_role.arn

  container_definitions = jsonencode([
    {
      name  = "livekit-server"
      image = "${aws_ecr_repository.zippygo_livekit_server.repository_url}:latest"
      
      essential = true
      
      portMappings = [
        {
          containerPort = 7880
          protocol      = "tcp"
        },
        {
          containerPort = 7881
          protocol      = "tcp"
        }
      ]
      
      # Environment variables from secrets
      secrets = [
        {
          name      = "LIVEKIT_KEY"
          valueFrom = "${data.aws_secretsmanager_secret.zippygo_livekit_server_config.arn}:LIVEKIT_KEY::"
        },
        {
          name      = "LIVEKIT_SECRET"
          valueFrom = "${data.aws_secretsmanager_secret.zippygo_livekit_server_config.arn}:LIVEKIT_SECRET::"
        }
      ]
      
      environment = [
        {
          name  = "LIVEKIT_DOMAIN"
          value = "${var.livekit_subdomain}.${var.domain_name}"
        }
      ]
      
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.zippygo_livekit_server.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "ecs"
        }
      }
      
      healthCheck = {
        command = ["CMD-SHELL", "curl -f http://localhost:7880/health || exit 1"]
        interval = 30
        timeout = 5
        retries = 3
        startPeriod = 60
      }
    }
  ])

  tags = {
    Name = "${var.project_name}_livekit_server_task_definition"
  }
}

# ECS Service for LiveKit Server
resource "aws_ecs_service" "zippygo_livekit_server" {
  name            = "${var.project_name}_livekit_server_service"
  cluster         = aws_ecs_cluster.zippygo_cluster.id
  task_definition = aws_ecs_task_definition.zippygo_livekit_server.arn
  desired_count   = 1
  launch_type     = "FARGATE"

  # IMPORTANT: LiveKit server needs public subnets for WebRTC
  network_configuration {
    subnets          = aws_subnet.zippygo_public[*].id
    security_groups  = [aws_security_group.zippygo_livekit_server.id]
    assign_public_ip = true  # CRITICAL for WebRTC
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.zippygo_livekit_tg.arn
    container_name   = "livekit-server"
    container_port   = 7880
  }

  depends_on = [
    aws_lb_listener.zippygo_https,
    aws_lb_listener_rule.zippygo_livekit_rule
  ]

  tags = {
    Name = "${var.project_name}_livekit_server_service"
  }
}