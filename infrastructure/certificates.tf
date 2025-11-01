# ZippyGo Voice Agent Infrastructure - SSL Certificates

# SSL Certificate for LiveKit Server
resource "aws_acm_certificate" "zippygo_livekit_cert" {
  domain_name       = "${var.livekit_subdomain}.${var.domain_name}"
  validation_method = "DNS"

  tags = {
    Name = "${var.project_name}_livekit_certificate"
  }

  lifecycle {
    create_before_destroy = true
  }
}

# SSL Certificate for Voice Agent API
resource "aws_acm_certificate" "zippygo_api_cert" {
  domain_name       = "${var.api_subdomain}.${var.domain_name}"
  validation_method = "DNS"

  tags = {
    Name = "${var.project_name}_api_certificate"
  }

  lifecycle {
    create_before_destroy = true
  }
}

# DNS validation records for LiveKit certificate
resource "aws_route53_record" "zippygo_livekit_cert_validation" {
  for_each = {
    for dvo in aws_acm_certificate.zippygo_livekit_cert.domain_validation_options : dvo.domain_name => {
      name   = dvo.resource_record_name
      record = dvo.resource_record_value
      type   = dvo.resource_record_type
    }
  }

  allow_overwrite = true
  name            = each.value.name
  records         = [each.value.record]
  ttl             = 60
  type            = each.value.type
  zone_id         = data.aws_route53_zone.zippygo.zone_id
}

# DNS validation records for API certificate
resource "aws_route53_record" "zippygo_api_cert_validation" {
  for_each = {
    for dvo in aws_acm_certificate.zippygo_api_cert.domain_validation_options : dvo.domain_name => {
      name   = dvo.resource_record_name
      record = dvo.resource_record_value
      type   = dvo.resource_record_type
    }
  }

  allow_overwrite = true
  name            = each.value.name
  records         = [each.value.record]
  ttl             = 60
  type            = each.value.type
  zone_id         = data.aws_route53_zone.zippygo.zone_id
}

# Certificate validation for LiveKit
resource "aws_acm_certificate_validation" "zippygo_livekit_cert" {
  certificate_arn         = aws_acm_certificate.zippygo_livekit_cert.arn
  validation_record_fqdns = [for record in aws_route53_record.zippygo_livekit_cert_validation : record.fqdn]

  timeouts {
    create = "10m"
  }
}

# Certificate validation for API
resource "aws_acm_certificate_validation" "zippygo_api_cert" {
  certificate_arn         = aws_acm_certificate.zippygo_api_cert.arn
  validation_record_fqdns = [for record in aws_route53_record.zippygo_api_cert_validation : record.fqdn]

  timeouts {
    create = "10m"
  }
}