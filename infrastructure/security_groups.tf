# ZippyGo Voice Agent Infrastructure - Security Groups

# ALB Security Group
resource "aws_security_group" "zippygo_alb" {
  name_prefix = "${var.project_name}_alb_"
  vpc_id      = aws_vpc.zippygo_vpc.id

  # HTTP
  ingress {
    description = "HTTP"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  # HTTPS
  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  # All outbound traffic
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${var.project_name}_alb_sg"
  }

  lifecycle {
    create_before_destroy = true
  }
}

# LiveKit Server Security Group
resource "aws_security_group" "zippygo_livekit_server" {
  name_prefix = "${var.project_name}_livekit_"
  vpc_id      = aws_vpc.zippygo_vpc.id

  # HTTP API (from ALB)
  ingress {
    description     = "HTTP API from ALB"
    from_port       = 7880
    to_port         = 7880
    protocol        = "tcp"
    security_groups = [aws_security_group.zippygo_alb.id]
  }

  # WebRTC TCP (from anywhere for WebRTC)
  ingress {
    description = "WebRTC TCP"
    from_port   = 7881
    to_port     = 7881
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  # WebRTC UDP range (CRITICAL for WebRTC)
  ingress {
    description = "WebRTC UDP Range"
    from_port   = 50000
    to_port     = 60000
    protocol    = "udp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  # TURN server UDP (optional)
  ingress {
    description = "TURN UDP"
    from_port   = 3478
    to_port     = 3478
    protocol    = "udp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  # TURN server TLS (optional)
  ingress {
    description = "TURN TLS"
    from_port   = 5349
    to_port     = 5349
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  # All outbound traffic
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${var.project_name}_livekit_server_sg"
  }

  lifecycle {
    create_before_destroy = true
  }
}

# Voice Agent Security Group
resource "aws_security_group" "zippygo_voice_agent" {
  name_prefix = "${var.project_name}_voice_agent_"
  vpc_id      = aws_vpc.zippygo_vpc.id

  # HTTP API (from ALB only)
  ingress {
    description     = "HTTP API from ALB"
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.zippygo_alb.id]
  }

  # All outbound traffic
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${var.project_name}_voice_agent_sg"
  }

  lifecycle {
    create_before_destroy = true
  }
}