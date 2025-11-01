# ZippyGo v2 Enhanced Monitoring and Cost Optimization
# Comprehensive monitoring for multi-room architecture

# CloudWatch Dashboard for v2
resource "aws_cloudwatch_dashboard" "zippygo_v2" {
  dashboard_name = "ZippyGo-v2-Production"
  
  dashboard_body = jsonencode({
    widgets = [
      {
        type   = "metric"
        x      = 0
        y      = 0
        width  = 12
        height = 6
        
        properties = {
          metrics = [
            ["AWS/ECS", "CPUUtilization", "ServiceName", aws_ecs_service.voice_agent_v2.name],
            [".", "MemoryUtilization", ".", "."],
            ["ZippyGo/V2", "ActiveRooms", "ServiceName", aws_ecs_service.voice_agent_v2.name],
            [".", "RoomJoinLatency", ".", "."]
          ]
          period = 300
          stat   = "Average"
          region = var.aws_region
          title  = "v2 Multi-Room Performance"
          yAxis = {
            left = {
              min = 0
              max = 100
            }
          }
        }
      },
      {
        type   = "metric"
        x      = 12
        y      = 0
        width  = 12
        height = 6
        
        properties = {
          metrics = [
            ["AWS/DynamoDB", "ConsumedReadCapacityUnits", "TableName", aws_dynamodb_table.sessions.name],
            [".", "ConsumedWriteCapacityUnits", ".", "."],
            [".", "SuccessfulRequestLatency", ".", ".", "Operation", "GetItem"],
            [".", "SuccessfulRequestLatency", ".", ".", "Operation", "PutItem"]
          ]
          period = 300
          stat   = "Sum"
          region = var.aws_region
          title  = "DynamoDB Performance"
        }
      },
      {
        type   = "metric"
        x      = 0
        y      = 6
        width  = 24
        height = 6
        
        properties = {
          metrics = [
            ["AWS/ApplicationELB", "RequestCount", "LoadBalancer", aws_lb.main.arn_suffix],
            [".", "ResponseTime", ".", "."],
            [".", "HTTPCode_Target_2XX_Count", ".", "."],
            [".", "HTTPCode_Target_4XX_Count", ".", "."],
            [".", "HTTPCode_Target_5XX_Count", ".", "."]
          ]
          period = 300
          stat   = "Sum"
          region = var.aws_region
          title  = "Load Balancer Performance"
        }
      }
    ]
  })
}

# Critical alarms for v2
resource "aws_cloudwatch_metric_alarm" "high_room_count" {
  alarm_name          = "${var.project_name}-v2-high-room-count"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = "2"
  metric_name         = "ActiveRooms"
  namespace           = "ZippyGo/V2"
  period              = "300"
  statistic           = "Average"
  threshold           = tostring(var.max_concurrent_rooms * 0.9)  # Alert at 90% of capacity
  alarm_description   = "High number of active rooms - approaching capacity"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  
  dimensions = {
    ServiceName = aws_ecs_service.voice_agent_v2.name
  }
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    Severity    = "high"
  }
}

resource "aws_cloudwatch_metric_alarm" "high_join_latency" {
  alarm_name          = "${var.project_name}-v2-high-join-latency"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = "3"
  metric_name         = "RoomJoinLatency"
  namespace           = "ZippyGo/V2"
  period              = "300"
  statistic           = "Average"
  threshold           = "2000"  # 2 seconds in milliseconds
  alarm_description   = "Room join latency exceeding 2 second target"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  
  dimensions = {
    ServiceName = aws_ecs_service.voice_agent_v2.name
  }
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    Severity    = "medium"
  }
}

resource "aws_cloudwatch_metric_alarm" "dynamodb_high_latency" {
  alarm_name          = "${var.project_name}-v2-dynamodb-high-latency"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = "2"
  metric_name         = "SuccessfulRequestLatency"
  namespace           = "AWS/DynamoDB"
  period              = "300"
  statistic           = "Average"
  threshold           = "50"  # 50ms threshold
  alarm_description   = "DynamoDB request latency too high"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  
  dimensions = {
    TableName = aws_dynamodb_table.sessions.name
    Operation = "GetItem"
  }
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    Severity    = "high"
  }
}

resource "aws_cloudwatch_metric_alarm" "memory_leak_detection" {
  alarm_name          = "${var.project_name}-v2-memory-leak-detection"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = "3"
  metric_name         = "MemoryUtilization"
  namespace           = "AWS/ECS"
  period              = "300"
  statistic           = "Average"
  threshold           = "85"  # 85% memory usage
  alarm_description   = "Potential memory leak - high sustained memory usage"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  
  dimensions = {
    ServiceName = aws_ecs_service.voice_agent_v2.name
  }
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    Severity    = "critical"
  }
}

resource "aws_cloudwatch_metric_alarm" "ecs_service_unhealthy" {
  alarm_name          = "${var.project_name}-v2-ecs-service-unhealthy"
  comparison_operator = "LessThanThreshold"
  evaluation_periods  = "2"
  metric_name         = "RunningTaskCount"
  namespace           = "AWS/ECS"
  period              = "300"
  statistic           = "Average"
  threshold           = "1"  # Alert if no tasks running
  alarm_description   = "ECS service has no running tasks"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  
  dimensions = {
    ServiceName = aws_ecs_service.voice_agent_v2.name
    ClusterName = aws_ecs_cluster.main.name
  }
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    Severity    = "critical"
  }
}

# Cost anomaly detection
resource "aws_ce_anomaly_detector" "zippygo_v2" {
  name         = "${var.project_name}-v2-cost-anomaly"
  monitor_type = "DIMENSIONAL"
  
  specification = jsonencode({
    Dimension     = "SERVICE"
    MatchOptions  = ["EQUALS"]
    Values        = ["Amazon Elastic Container Service - Compute"]
  })
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    Purpose     = "cost-optimization"
  }
}

resource "aws_ce_anomaly_subscription" "cost_alerts" {
  name      = "${var.project_name}-v2-cost-alerts"
  frequency = "DAILY"
  
  monitor_arn_list = [
    aws_ce_anomaly_detector.zippygo_v2.arn
  ]
  
  subscriber {
    type    = "EMAIL"
    address = var.admin_email
  }
  
  threshold_expression {
    and {
      dimension {
        key           = "ANOMALY_TOTAL_IMPACT_ABSOLUTE"
        values        = ["50"]  # Alert on $50+ anomalies
        match_options = ["GREATER_THAN_OR_EQUAL"]
      }
    }
  }
  
  tags = {
    Environment = var.environment
    Version     = "v2"
    Purpose     = "cost-monitoring"
  }
}

# SNS topic for alerts
resource "aws_sns_topic" "alerts" {
  name = "${var.project_name}-v2-alerts"
  
  tags = {
    Environment = var.environment
    Version     = "v2"
  }
}

resource "aws_sns_topic_subscription" "email_alerts" {
  count     = var.admin_email != "" ? 1 : 0
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.admin_email
}

resource "aws_sns_topic_subscription" "sms_critical" {
  count     = var.admin_phone != "" ? 1 : 0
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "sms"
  endpoint  = var.admin_phone  # For critical alerts
}

# Custom CloudWatch metrics for v2 multi-room functionality
resource "aws_cloudwatch_log_metric_filter" "room_join_latency" {
  name           = "${var.project_name}-v2-room-join-latency"
  log_group_name = aws_cloudwatch_log_group.voice_agent_v2.name
  pattern        = "[timestamp, level, message=\"Room joined\", latency_ms]"
  
  metric_transformation {
    name      = "RoomJoinLatency"
    namespace = "ZippyGo/V2"
    value     = "$latency_ms"
    
    default_value = "0"
  }
}

resource "aws_cloudwatch_log_metric_filter" "active_rooms" {
  name           = "${var.project_name}-v2-active-rooms"
  log_group_name = aws_cloudwatch_log_group.voice_agent_v2.name
  pattern        = "[timestamp, level, message=\"Active rooms count\", count]"
  
  metric_transformation {
    name      = "ActiveRooms"
    namespace = "ZippyGo/V2"
    value     = "$count"
    
    default_value = "0"
  }
}

resource "aws_cloudwatch_log_metric_filter" "framework_errors" {
  name           = "${var.project_name}-v2-framework-errors"
  log_group_name = aws_cloudwatch_log_group.voice_agent_v2.name
  pattern        = "[timestamp, level=\"ERROR\", message]"
  
  metric_transformation {
    name      = "FrameworkErrors"
    namespace = "ZippyGo/V2"
    value     = "1"
    
    default_value = "0"
  }
}