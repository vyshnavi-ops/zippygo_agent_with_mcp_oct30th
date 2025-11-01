# ZippyGo Voice Agent Infrastructure - Application Load Balancer

# Application Load Balancer
resource "aws_lb" "zippygo_alb" {
  name               = "${var.project_name}-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.zippygo_alb.id]
  subnets            = aws_subnet.zippygo_public[*].id

  enable_deletion_protection = false

  tags = {
    Name = "${var.project_name}_alb"
  }
}

# Target Group for LiveKit Server
resource "aws_lb_target_group" "zippygo_livekit_tg" {
  name        = "${var.project_name}-livekit-tg"
  port        = 7880
  protocol    = "HTTP"
  vpc_id      = aws_vpc.zippygo_vpc.id
  target_type = "ip"

  health_check {
    enabled             = true
    healthy_threshold   = 2
    interval            = 30
    matcher             = "200"
    path                = "/health"
    port                = "traffic-port"
    protocol            = "HTTP"
    timeout             = 5
    unhealthy_threshold = 2
  }

  tags = {
    Name = "${var.project_name}_livekit_target_group"
  }
}

# Target Group for Voice Agent
resource "aws_lb_target_group" "zippygo_voice_agent_tg" {
  name        = "${var.project_name}-voice-agent-tg"
  port        = 8000
  protocol    = "HTTP"
  vpc_id      = aws_vpc.zippygo_vpc.id
  target_type = "ip"

  health_check {
    enabled             = true
    healthy_threshold   = 2
    interval            = 30
    matcher             = "200"
    path                = "/health"
    port                = "traffic-port"
    protocol            = "HTTP"
    timeout             = 5
    unhealthy_threshold = 2
  }

  tags = {
    Name = "${var.project_name}_voice_agent_target_group"
  }
}

# HTTPS Listener
resource "aws_lb_listener" "zippygo_https" {
  load_balancer_arn = aws_lb.zippygo_alb.arn
  port              = "443"
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS-1-2-2017-01"
  certificate_arn   = aws_acm_certificate_validation.zippygo_livekit_cert.certificate_arn

  # Default action - forward to LiveKit (will be overridden by rules)
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.zippygo_livekit_tg.arn
  }
}

# Additional certificate for API domain
resource "aws_lb_listener_certificate" "zippygo_api_cert" {
  listener_arn    = aws_lb_listener.zippygo_https.arn
  certificate_arn = aws_acm_certificate_validation.zippygo_api_cert.certificate_arn
}

# HTTP Listener (redirect to HTTPS)
resource "aws_lb_listener" "zippygo_http" {
  load_balancer_arn = aws_lb.zippygo_alb.arn
  port              = "80"
  protocol          = "HTTP"

  default_action {
    type = "redirect"

    redirect {
      port        = "443"
      protocol    = "HTTPS"
      status_code = "HTTP_301"
    }
  }
}

# Listener Rule for LiveKit Server
resource "aws_lb_listener_rule" "zippygo_livekit_rule" {
  listener_arn = aws_lb_listener.zippygo_https.arn
  priority     = 100

  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.zippygo_livekit_tg.arn
  }

  condition {
    host_header {
      values = ["${var.livekit_subdomain}.${var.domain_name}"]
    }
  }
}

# Listener Rule for Voice Agent API
resource "aws_lb_listener_rule" "zippygo_voice_agent_rule" {
  listener_arn = aws_lb_listener.zippygo_https.arn
  priority     = 200

  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.zippygo_voice_agent_tg.arn
  }

  condition {
    host_header {
      values = ["${var.api_subdomain}.${var.domain_name}"]
    }
  }
}