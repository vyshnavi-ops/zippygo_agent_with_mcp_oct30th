# ZippyGo Voice Agent Infrastructure - Outputs

output "vpc_id" {
  description = "ID of the VPC"
  value       = aws_vpc.zippygo_vpc.id
}

output "public_subnet_ids" {
  description = "IDs of the public subnets"
  value       = aws_subnet.zippygo_public[*].id
}

output "private_subnet_ids" {
  description = "IDs of the private subnets"
  value       = aws_subnet.zippygo_private[*].id
}

output "alb_dns_name" {
  description = "DNS name of the Application Load Balancer"
  value       = aws_lb.zippygo_alb.dns_name
}

output "alb_zone_id" {
  description = "Zone ID of the Application Load Balancer"
  value       = aws_lb.zippygo_alb.zone_id
}

output "livekit_ecr_repository_url" {
  description = "URL of the LiveKit ECR repository"
  value       = aws_ecr_repository.zippygo_livekit_server.repository_url
}

output "voice_agent_ecr_repository_url" {
  description = "URL of the Voice Agent ECR repository"
  value       = aws_ecr_repository.zippygo_voice_agent.repository_url
}

output "livekit_domain" {
  description = "LiveKit server domain"
  value       = "${var.livekit_subdomain}.${var.domain_name}"
}

output "api_domain" {
  description = "Voice agent API domain"
  value       = "${var.api_subdomain}.${var.domain_name}"
}

output "ecs_cluster_name" {
  description = "Name of the ECS cluster"
  value       = aws_ecs_cluster.zippygo_cluster.name
}

output "livekit_service_name" {
  description = "Name of the LiveKit ECS service"
  value       = aws_ecs_service.zippygo_livekit_server.name
}

output "voice_agent_service_name" {
  description = "Name of the Voice Agent ECS service"
  value       = aws_ecs_service.zippygo_voice_agent.name
}