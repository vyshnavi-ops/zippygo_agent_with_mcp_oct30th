# ZippyGo Voice Agent with MCP Integration

A production-ready AI voice agent for flight booking built with LiveKit Agents Framework, featuring multi-room architecture, MCP (Model Context Protocol) integration, and comprehensive AWS infrastructure.

## 🚀 Features

### Core Capabilities
- **🎤 Voice-First Interface**: Natural conversation flow with OpenAI Whisper STT and TTS
- **✈️ Flight Booking**: Complete end-to-end flight search, selection, and booking
- **💳 Payment Processing**: Secure payment handling with NMI gateway integration
- **🏢 Multi-Room Architecture**: Device-based room isolation for concurrent users
- **🔌 MCP Integration**: Model Context Protocol server for external tool integration
- **☁️ AWS Production Ready**: Full ECS/Fargate deployment with monitoring

### Technical Architecture
- **LiveKit Agents Framework**: v1.2.9 with latest plugins
- **Multi-User Support**: One agent per room with complete data isolation
- **Real-time Communication**: WebRTC-based voice streaming
- **Database Persistence**: DynamoDB for session and booking storage
- **Infrastructure as Code**: Complete Terraform configuration
- **Health Monitoring**: Comprehensive health checks and metrics

## 📋 Prerequisites

- **Python**: 3.9+ (recommended 3.11)
- **Node.js**: 18+ (for Lambda functions)
- **AWS Account**: With appropriate permissions
- **OpenAI API Key**: For voice processing
- **LiveKit Server**: Self-hosted or cloud instance

## 🛠️ Installation

### 1. Clone Repository
```bash
git clone https://github.com/vyshnavi-ops/zippygo_agent_with_mcp_oct30th.git
cd zippygo_agent_with_mcp_oct30th
```

### 2. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 3. Environment Configuration
Create a `.env` file in the project root:

```env
# LiveKit Configuration
LIVEKIT_URL=wss://your-livekit-server.com
LIVEKIT_API_KEY=your_api_key
LIVEKIT_API_SECRET=your_api_secret

# OpenAI Configuration
OPENAI_API_KEY=sk-your_openai_key

# AWS Configuration
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key

# Flight Booking APIs
DUFFEL_API_KEY=your_duffel_key
NMI_API_KEY=your_nmi_key
NMI_USERNAME=your_nmi_username
NMI_PASSWORD=your_nmi_password

# MCP Server
MCP_BASE_URL=https://flights-mcp.zippygo.ai/mcp

# Application Settings
ENVIRONMENT=development
LOG_LEVEL=INFO
```

## 🏃‍♂️ Quick Start

### Local Development
```bash
# Run the local testable version
python local_testable_assistant.py start

# Or run the production version locally
python main.py start
```

### Production Deployment
```bash
# Deploy infrastructure
cd infrastructure
terraform init
terraform plan -var-file="production.tfvars"
terraform apply -var-file="production.tfvars"

# Build and deploy containers
docker build -t zippygo-voice-agent .
# Push to ECR and update ECS service
```

## 📁 Project Structure

```
├── 📄 README.md                   # Project documentation
├── 📄 main.py                     # Production agent entry point
├── 📄 assistant.py                # Core agent implementation
├── 📄 local_testable_assistant.py # Local development version
├── 📄 requirements.txt            # Python dependencies
├── 📄 Dockerfile                  # Container configuration
├── 📄 .env                        # Environment variables (template)
├── 📄 __init__.py                 # Python package initialization
├── 📄 task-def-clean.json         # ECS task definition
├── 📄 project_tech_description.md # Technical architecture details
├── 📄 ZippyGo-Architecture-Flow.md # System architecture flow
│
├── 📁 infrastructure/             # Terraform Infrastructure as Code
│   ├── 📄 main.tf                # Main Terraform configuration
│   ├── 📄 ecs-voice-agent-v2.tf  # ECS service definition
│   ├── 📄 alb.tf                 # Application Load Balancer
│   ├── 📄 dynamodb.tf            # DynamoDB tables
│   ├── 📄 lambda.tf              # Lambda functions
│   ├── 📄 variables.tf           # Terraform variables
│   ├── 📄 outputs.tf             # Terraform outputs
│   └── 📄 *.tf                   # Additional AWS resources
│
├── 📁 lambda_v2/                  # Token Service Lambda Function
│   ├── 📄 index.js               # Lambda function handler
│   ├── 📄 package.json           # Node.js dependencies
│   └── 📄 README.md              # Lambda deployment guide
│
└── 📁 utils/                      # Utility Modules
    ├── 📄 __init__.py            # Package initialization
    ├── 📄 db.py                  # Database operations (DynamoDB)
    ├── 📄 dynamodb.py            # DynamoDB client and operations
    ├── 📄 logging.py             # Centralized logging configuration
    ├── 📄 config.py              # Environment configuration management
    ├── 📄 redis_cache.py         # Redis caching utilities
    └── 📄 s3_storage.py          # S3 storage operations
```

## 🏗️ Architecture Overview

### Multi-Room Architecture
```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Device A      │    │   Device B      │    │   Device C      │
│   Room: dev_123 │    │   Room: dev_456 │    │   Room: dev_789 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
                    ┌─────────────────┐
                    │  LiveKit Server │
                    │  (Load Balanced)│
                    └─────────────────┘
                                 │
                    ┌─────────────────┐
                    │  ECS Fargate    │
                    │  Voice Agents   │
                    │  (Auto-scaling) │
                    └─────────────────┘
```

### Data Flow
1. **Token Generation**: Lambda issues device-specific room tokens
2. **Room Creation**: Each device gets isolated room (`device_{hash}`)
3. **Agent Auto-Join**: Agent automatically joins when user connects
4. **Voice Processing**: Real-time STT/TTS with OpenAI
5. **Tool Execution**: MCP server handles flight booking operations
6. **Data Persistence**: DynamoDB stores session and booking data

## 🔧 Configuration

### Environment Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `LIVEKIT_URL` | LiveKit server WebSocket URL | ✅ | - |
| `LIVEKIT_API_KEY` | LiveKit API key | ✅ | - |
| `LIVEKIT_API_SECRET` | LiveKit API secret | ✅ | - |
| `OPENAI_API_KEY` | OpenAI API key for voice processing | ✅ | - |
| `DUFFEL_API_KEY` | Duffel API key for flight search | ✅ | - |
| `NMI_API_KEY` | NMI payment gateway API key | ✅ | - |
| `MCP_BASE_URL` | MCP server endpoint | ❌ | `https://flights-mcp.zippygo.ai/mcp` |
| `AWS_REGION` | AWS region for DynamoDB | ❌ | `us-east-1` |
| `LOG_LEVEL` | Logging level | ❌ | `INFO` |

### MCP Server Configuration
The agent integrates with an external MCP server for flight booking operations:

- **Search Flights**: Real-time flight availability
- **Get Offer Details**: Detailed flight information
- **Seat Selection**: Interactive seat maps
- **Payment Processing**: Secure payment handling
- **Booking Confirmation**: Order creation and management

## 🚀 Deployment

### AWS Infrastructure
The project includes complete Terraform configuration for AWS deployment:

#### Core Services
- **ECS Fargate**: Containerized agent deployment
- **Application Load Balancer**: Traffic distribution
- **DynamoDB**: Session and booking storage
- **Lambda**: Token generation service
- **Route53**: DNS management
- **ACM**: SSL certificate management

#### Deployment Steps
1. **Configure AWS credentials**
2. **Update `production.tfvars`** with your values
3. **Deploy infrastructure**:
   ```bash
   cd infrastructure
   terraform init
   terraform apply -var-file="production.tfvars"
   ```
4. **Build and push container**:
   ```bash
   docker build -t zippygo-voice-agent .
   aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account>.dkr.ecr.us-east-1.amazonaws.com
   docker tag zippygo-voice-agent:latest <account>.dkr.ecr.us-east-1.amazonaws.com/zippygo-voice-agent:latest
   docker push <account>.dkr.ecr.us-east-1.amazonaws.com/zippygo-voice-agent:latest
   ```

### Health Monitoring
The agent includes comprehensive health checks:

- **`/health`**: Overall system health
- **`/health/ready`**: Readiness probe for ECS
- **`/health/live`**: Liveness probe for ECS
- **`/metrics`**: Basic metrics endpoint

## 🧪 Testing

### Local Testing
```bash
# Run local development version
python local_testable_assistant.py start

# Test with LiveKit CLI
lk room create --name test-room
lk token create --room test-room --identity test-user
```

### Production Testing
```bash
# Test token generation
curl -X POST "https://your-api-gateway/prod/token" \
  -H "Content-Type: application/json" \
  -d '{"deviceId":"test_device_123"}'

# Test health endpoints
curl https://your-alb-url/health
curl https://your-alb-url/health/ready
```

## 📊 Monitoring

### CloudWatch Metrics
- **ECS Service Metrics**: CPU, memory, task count
- **ALB Metrics**: Request count, latency, errors
- **Lambda Metrics**: Invocations, duration, errors
- **DynamoDB Metrics**: Read/write capacity, throttling

### Logging
- **Structured Logging**: JSON format for easy parsing
- **Log Levels**: DEBUG, INFO, WARNING, ERROR
- **Context Tracking**: Session ID, device ID, room name
- **Error Tracking**: Detailed error messages and stack traces

## 🔒 Security

### Data Protection
- **Payment Data**: Sensitive payment information excluded from logs/storage
- **Session Isolation**: Complete data isolation between devices/rooms
- **Encryption**: All data encrypted in transit and at rest
- **Access Control**: IAM roles with least privilege principle

### API Security
- **HTTPS Only**: All endpoints use TLS encryption
- **CORS Configuration**: Proper cross-origin resource sharing
- **Rate Limiting**: Protection against abuse
- **Input Validation**: Comprehensive input sanitization

## 🤝 Contributing

1. **Fork the repository**
2. **Create a feature branch**: `git checkout -b feature/amazing-feature`
3. **Commit changes**: `git commit -m 'Add amazing feature'`
4. **Push to branch**: `git push origin feature/amazing-feature`
5. **Open a Pull Request**

### Development Guidelines
- Follow existing code style and patterns
- Add tests for new functionality
- Update documentation for changes
- Ensure all health checks pass

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

### Common Issues

#### Agent Not Connecting
- Verify LiveKit server is running and accessible
- Check `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET`
- Ensure network connectivity to LiveKit server

#### Voice Processing Issues
- Verify `OPENAI_API_KEY` is valid and has sufficient credits
- Check audio device permissions in browser/app
- Monitor OpenAI API rate limits

#### Payment Processing Errors
- Verify NMI credentials are correct
- Check payment gateway connectivity
- Review transaction logs in NMI dashboard

#### Database Connection Issues
- Verify AWS credentials and permissions
- Check DynamoDB table existence and configuration
- Monitor AWS service health status

### Getting Help
- **Issues**: [GitHub Issues](https://github.com/vyshnavi-ops/zippygo_agent_with_mcp_oct30th/issues)
- **Documentation**: Check inline code comments and docstrings
- **Logs**: Enable DEBUG logging for detailed troubleshooting

## 🔄 Version History

- **v2.0.0**: Multi-room architecture with MCP integration
- **v1.0.0**: Initial production release
- **v0.9.0**: Beta release with basic functionality

## 🙏 Acknowledgments

- **LiveKit Team**: For the excellent real-time communication framework
- **OpenAI**: For powerful voice processing capabilities
- **AWS**: For robust cloud infrastructure
- **Duffel**: For comprehensive flight booking API
- **Community**: For feedback and contributions

---

**Built with ❤️ for seamless voice-powered flight booking experiences**