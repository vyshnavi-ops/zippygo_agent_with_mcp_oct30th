# ZippyGo Lambda Token Service v2

## Overview
Production-ready Lambda function for generating LiveKit access tokens with device-based room isolation.

## Features
- ✅ Device-based room isolation (one room per device)
- ✅ Frontend userId as participant identity (fixes backend data delivery)
- ✅ Fallback identity for backward compatibility
- ✅ AWS Secrets Manager integration
- ✅ DynamoDB room tracking (optional)
- ✅ CORS support
- ✅ Comprehensive error handling

## Dependencies Included
- `livekit-server-sdk`: ^2.6.0
- `@aws-sdk/client-secrets-manager`: ^3.600.0
- `@aws-sdk/client-dynamodb`: ^3.600.0

## Deployment Instructions

### 1. Create ZIP Package
```bash
# In the lambda_v2 directory
zip -r ../zippygo-token-service-v2.zip .
```

### 2. Upload to AWS Lambda
1. Go to AWS Lambda Console
2. Select your function (or create new one)
3. Upload the ZIP file
4. Set handler to: `index.handler`
5. Set runtime to: `Node.js 18.x` or `Node.js 20.x`

### 3. Environment Variables
Set these in Lambda Configuration → Environment Variables:
```
LIVEKIT_WS_URL=wss://livekit.zippygo.ai
AWS_REGION=us-east-1
ENABLE_DYNAMO_TRACKING=false (set to 'true' to enable room tracking)
DYNAMODB_TABLE_NAME=zippygo_v2_sessions (optional, only if tracking enabled)
```

### 4. IAM Permissions
Ensure Lambda execution role has these permissions:
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "secretsmanager:GetSecretValue"
      ],
      "Resource": "arn:aws:secretsmanager:us-east-1:*:secret:zippygo/livekit_keys-*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:PutItem"
      ],
      "Resource": "arn:aws:dynamodb:us-east-1:*:table/zippygo_v2_sessions"
    }
  ]
}
```

### 5. AWS Secrets Manager
Ensure secret `zippygo/livekit_keys` contains:
```json
{
  "api_key": "your_livekit_api_key",
  "api_secret": "your_livekit_api_secret"
}
```

## API Usage

### v2 Device-Based (Recommended)
```javascript
POST /token
{
  "deviceId": "device_123",
  "metadata": {
    "userId": "user_456",
    "source": "zippygo-mobile-production"
  }
}
```

### v1 Legacy (Backward Compatibility)
```javascript
POST /token
{
  "identity": "user_123",
  "roomName": "room_456"
}
```

## Response Format
```javascript
{
  "token": "eyJhbGciOiJIUzI1NiJ9...",
  "wsUrl": "wss://livekit.zippygo.ai",
  "roomName": "device_abc123def456",
  "deviceId": "device_123",
  "identity": "user_456",
  "expiresAt": 1234567890,
  "version": "v2-production",
  "authType": "device-based"
}
```

## Key Features

### Identity Resolution
- **With userId**: Uses `metadata.userId` as participant identity
- **Without userId**: Falls back to `mobile_user_${deviceId}`
- **Critical**: JWT identity now matches frontend expectation

### Room Isolation
- Each device gets a unique room: `device_${hash(deviceId).slice(0,12)}`
- Complete data isolation between devices
- Deterministic room names for reconnection

### Error Handling
- Comprehensive error messages
- CloudWatch logging for debugging
- Graceful fallbacks for non-critical features

## Testing
```bash
curl -X POST "https://your-api-gateway-url/prod/token" \
  -H "Content-Type: application/json" \
  -d '{"deviceId":"test_device_123","metadata":{"userId":"user_12345"}}'
```

## Troubleshooting

### Common Issues
1. **500 Internal Server Error**: Check CloudWatch logs for specific error
2. **Missing credentials**: Verify secret exists and IAM permissions
3. **Identity mismatch**: Ensure frontend sends `metadata.userId`

### CloudWatch Logs
Check `/aws/lambda/your-function-name` for detailed error messages.