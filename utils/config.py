"""
Centralized configuration management for Zippy Voice Flight Booking Agent.
Handles all environment variables and API key access.
Production Configuration for Redis, S3, and Session Management
"""
import os
from dataclasses import dataclass
from typing import Optional
import os
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger("zippy.config")


class Config:
    """Centralized configuration management."""
    
    def __init__(self):
        self._cache = {}
        # CRITICAL FIX: Automatically load .env file before loading config
        self._load_dotenv()
        self._load_config()
    
    def _load_dotenv(self):
        """Automatically load .env file if it exists."""
        try:
            from dotenv import load_dotenv
            import os
            
            # Check if .env file exists
            env_path = os.path.join(os.getcwd(), '.env')
            if os.path.exists(env_path):
                load_dotenv(env_path)
                print(f"✅ Loaded .env file from {env_path}")
            else:
                print("⚠️  No .env file found, using system environment variables")
        except ImportError:
            print("⚠️  python-dotenv not installed, using system environment variables only")
        except Exception as e:
            print(f"⚠️  Error loading .env file: {e}")
    
    def _load_config(self):
        """Load all configuration from environment variables."""
        # OpenAI Configuration
        self.openai_api_key = self._get_required("OPENAI_API_KEY")
        self.openai_model = self._get_optional("OPENAI_MODEL", "gpt-4o-mini")
        self.openai_stt_model = self._get_optional("OPENAI_STT_MODEL", "gpt-4o-mini-transcribe")
        self.openai_tts_model = self._get_optional("OPENAI_TTS_MODEL", "tts-1-hd")
        self.openai_tts_voice = self._get_optional("OPENAI_TTS_VOICE", "nova")
        self.openai_use_realtime = self._get_optional("OPENAI_USE_REALTIME", "true").lower() == "true"
        
        # LiveKit Configuration
        self.livekit_url = self._get_optional("LIVEKIT_URL")
        self.livekit_api_key = self._get_optional("LIVEKIT_API_KEY")
        self.livekit_api_secret = self._get_optional("LIVEKIT_API_SECRET")

        # AWS Configuration
        self.aws_access_key_id = self._get_optional("AWS_ACCESS_KEY_ID")
        self.aws_secret_access_key = self._get_optional("AWS_SECRET_ACCESS_KEY")
        self.aws_region = self._get_optional("AWS_REGION", "us-east-1")
        self.bedrock_model = self._get_optional("BEDROCK_MODEL", "anthropic.claude-3-sonnet-20240229-v1:0")
        
        # Duffel Configuration
        self.duffel_api_key = self._get_optional("DUFFEL_API_KEY")
        self.duffel_api_url = self._get_optional("DUFFEL_API_URL", "https://api.duffel.com")
        self.duffel_sandbox_mode = self._get_optional("DUFFEL_SANDBOX_MODE", "true").lower() == "true"
        
        # NMI Configuration
        self.nmi_api_key = self._get_optional("NMI_API_KEY")
        self.nmi_username = self._get_optional("NMI_USERNAME")
        self.nmi_password = self._get_optional("NMI_PASSWORD")
        self.nmi_terminal_id = self._get_optional("NMI_TERMINAL_ID")
        self.nmi_api_url = self._get_optional("NMI_API_URL", "https://secure.networkmerchants.com/api/transact.php")
        self.nmi_sandbox_mode = self._get_optional("NMI_SANDBOX_MODE", "true").lower() == "true"
        
        # Application Configuration
        self.environment = self._get_optional("ENVIRONMENT", "development")
        self.debug = self._get_optional("DEBUG", "false").lower() == "true"
        self.log_level = self._get_optional("LOG_LEVEL", "INFO")
        self.production = self._get_optional("PRODUCTION", "false").lower() == "true"
    

    def _get_required(self, key: str) -> str:
        """Get required environment variable."""
        value = os.getenv(key)
        if not value:
            raise ValueError(f"Required environment variable {key} is not set")
        return value
    
    def _get_optional(self, key: str, default: str = "") -> str:
        """Get optional environment variable with default."""
        return os.getenv(key, default)
    
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.production or self.environment.lower() == "production"
    
    def validate_required_keys(self) -> Dict[str, Any]:
        """Validate all required API keys are present."""
        required_keys = {
            "OPENAI_API_KEY": self.openai_api_key
        }
        
        if self.is_production():
            required_keys.update({
                "DUFFEL_API_KEY": self.duffel_api_key,
                "NMI_API_KEY": self.nmi_api_key,
                "NMI_USERNAME": self.nmi_username,
                "NMI_PASSWORD": self.nmi_password
            })
        
        missing_keys = [key for key, value in required_keys.items() if not value]
        
        return {
            "valid": len(missing_keys) == 0,
            "missing_keys": missing_keys,
            "message": f"Missing required keys: {', '.join(missing_keys)}" if missing_keys else "All required keys present"
        }
    
    def get_aws_credentials(self) -> Dict[str, str]:
        """Get AWS credentials for Bedrock."""
        return {
            "aws_access_key_id": self.aws_access_key_id,
            "aws_secret_access_key": self.aws_secret_access_key,
            "region_name": self.aws_region
        }
    
    def has_aws_credentials(self) -> bool:
        """Check if AWS credentials are available."""
        return bool(self.aws_access_key_id and self.aws_secret_access_key)
    
    def has_cartesia(self) -> bool:
        """Check if Cartesia is available."""
        return bool(self.cartesia_api_key)

@dataclass
class RedisConfig:
    """Redis ElastiCache configuration"""
    host: str = os.getenv("REDIS_HOST", "localhost")
    port: int = int(os.getenv("REDIS_PORT", "6379"))
    password: Optional[str] = os.getenv("REDIS_PASSWORD")
    db: int = int(os.getenv("REDIS_DB", "0"))
    ssl: bool = os.getenv("REDIS_SSL", "true").lower() == "true"
    session_ttl: int = int(os.getenv("SESSION_TTL_SECONDS", "3600"))  # 1 hour default
    max_retries: int = 3
    socket_connect_timeout: int = 5
    socket_timeout: int = 5

@dataclass
class S3Config:
    """S3 storage configuration for conversation/audio archival"""
    bucket_name: str = os.getenv("S3_BUCKET_NAME", "zippygo-conversations")
    region: str = os.getenv("AWS_REGION", "us-east-1")
    conversations_prefix: str = "conversations/"
    audio_prefix: str = "audio/"
    enabled: bool = os.getenv("S3_STORAGE_ENABLED", "false").lower() == "true"

@dataclass
class MCPConfig:
    """MCP server configuration"""
    base_url: str = os.getenv("MCP_BASE_URL", "https://flights-mcp.zippygo.ai/mcp")
    timeout: int = int(os.getenv("MCP_TIMEOUT", "30"))
    max_retries: int = 3

def get_redis_config() -> RedisConfig:
    """Get Redis configuration"""
    return RedisConfig()

def get_s3_config() -> S3Config:
    """Get S3 configuration"""
    return S3Config()

def get_mcp_config() -> MCPConfig:
    """Get MCP configuration"""
    return MCPConfig()

# Global configuration instance
_config = None


def get_config() -> Config:
    """Get the global configuration instance."""
    global _config
    if _config is None:
        _config = Config()
    return _config


def get_openai_api_key() -> str:
    """Get OpenAI API key."""
    return get_config().openai_api_key


def get_aws_credentials() -> Dict[str, str]:
    """Get AWS credentials."""
    return get_config().get_aws_credentials()


def is_production() -> bool:
    """Check if running in production."""
    return get_config().is_production()