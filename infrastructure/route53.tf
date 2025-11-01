# ZippyGo Voice Agent Infrastructure - Route53 DNS Records

# A record for LiveKit server
resource "aws_route53_record" "zippygo_livekit" {
  zone_id = data.aws_route53_zone.zippygo.zone_id
  name    = "${var.livekit_subdomain}.${var.domain_name}"
  type    = "A"

  alias {
    name                   = aws_lb.zippygo_alb.dns_name
    zone_id                = aws_lb.zippygo_alb.zone_id
    evaluate_target_health = true
  }
}

# A record for Voice Agent API
resource "aws_route53_record" "zippygo_api" {
  zone_id = data.aws_route53_zone.zippygo.zone_id
  name    = "${var.api_subdomain}.${var.domain_name}"
  type    = "A"

  alias {
    name                   = aws_lb.zippygo_alb.dns_name
    zone_id                = aws_lb.zippygo_alb.zone_id
    evaluate_target_health = true
  }
}