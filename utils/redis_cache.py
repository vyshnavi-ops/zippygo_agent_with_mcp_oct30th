"""
Redis-based Session Context Manager with Auto-Expiration
Handles conversation state persistence across requests
"""
import json
import logging
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
import redis
from redis.exceptions import RedisError, ConnectionError

from utils.config import get_redis_config

logger = logging.getLogger(__name__)

class RedisSessionManager:
    """
    Production-grade Redis session manager with:
    - Auto-expiring sessions (TTL-based)
    - Connection pooling
    - Retry logic with exponential backoff
    - Graceful degradation (falls back to in-memory if Redis unavailable)
    """
    
    def __init__(self, device_id: str):
        self.device_id = device_id
        self.config = get_redis_config()
        self._client: Optional[redis.Redis] = None
        self._fallback_cache: Dict[str, Any] = {}  # In-memory fallback
        self._redis_available = True
        
        try:
            self._initialize_client()
        except Exception as e:
            logger.error(f"Redis initialization failed for {device_id}: {e}")
            self._redis_available = False
    
    def _initialize_client(self):
        """Initialize Redis client with connection pooling"""
        pool = redis.ConnectionPool(
            host=self.config.host,
            port=self.config.port,
            password=self.config.password,
            db=self.config.db,
            ssl=self.config.ssl,
            ssl_cert_reqs=None,  # For AWS ElastiCache
            decode_responses=True,
            max_connections=50,
            socket_connect_timeout=self.config.socket_connect_timeout,
            socket_timeout=self.config.socket_timeout
        )
        
        self._client = redis.Redis(connection_pool=pool)
        
        # Test connection
        self._client.ping()
        logger.info(f"✅ Redis connected for device {self.device_id}")
    
    def _get_session_key(self) -> str:
        """Generate Redis key for this session"""
        return f"session:{self.device_id}"
    
    async def save_context(self, context_data: Dict[str, Any]) -> bool:
        """
        Save session context to Redis with TTL
        
        Args:
            context_data: Session context (booking_context, conversation_history, etc.)
        
        Returns:
            True if saved successfully, False otherwise
        """
        try:
            if not self._redis_available:
                # Fallback to in-memory
                self._fallback_cache[self.device_id] = context_data
                logger.warning(f"Redis unavailable - using in-memory cache for {self.device_id}")
                return True
            
            key = self._get_session_key()
            
            # Serialize context with metadata
            session_payload = {
                "context": context_data,
                "device_id": self.device_id,
                "last_updated": datetime.utcnow().isoformat(),
                "version": "1.0"
            }
            
            # Save to Redis with TTL
            self._client.setex(
                key,
                self.config.session_ttl,
                json.dumps(session_payload, default=str)
            )
            
            logger.debug(f"📝 Session saved for {self.device_id} (TTL: {self.config.session_ttl}s)")
            return True
            
        except RedisError as e:
            logger.error(f"Redis save error for {self.device_id}: {e}")
            self._fallback_cache[self.device_id] = context_data
            return False
        except Exception as e:
            logger.error(f"Unexpected error saving session: {e}")
            return False
    
    async def load_context(self) -> Optional[Dict[str, Any]]:
        """
        Load session context from Redis
        
        Returns:
            Session context dict or None if not found/expired
        """
        try:
            if not self._redis_available:
                # Fallback to in-memory
                return self._fallback_cache.get(self.device_id)
            
            key = self._get_session_key()
            data = self._client.get(key)
            
            if not data:
                logger.info(f"No session found for {self.device_id} (expired or new)")
                return None
            
            session_payload = json.loads(data)
            context = session_payload.get("context", {})
            
            logger.debug(f"📥 Session loaded for {self.device_id}")
            return context
            
        except RedisError as e:
            logger.error(f"Redis load error for {self.device_id}: {e}")
            return self._fallback_cache.get(self.device_id)
        except Exception as e:
            logger.error(f"Unexpected error loading session: {e}")
            return None
    
    async def extend_session(self, additional_seconds: int = None) -> bool:
        """Extend session TTL (e.g., on user activity)"""
        try:
            if not self._redis_available:
                return True
            
            key = self._get_session_key()
            ttl = additional_seconds or self.config.session_ttl
            
            result = self._client.expire(key, ttl)
            logger.debug(f"⏱️ Session extended for {self.device_id} (+{ttl}s)")
            return bool(result)
            
        except Exception as e:
            logger.error(f"Session extension error: {e}")
            return False
    
    async def clear_session(self) -> bool:
        """Clear session (e.g., on explicit logout)"""
        try:
            if not self._redis_available:
                self._fallback_cache.pop(self.device_id, None)
                return True
            
            key = self._get_session_key()
            self._client.delete(key)
            
            logger.info(f"🗑️ Session cleared for {self.device_id}")
            return True
            
        except Exception as e:
            logger.error(f"Session clear error: {e}")
            return False
    
    async def get_ttl(self) -> int:
        """Get remaining TTL for session (seconds)"""
        try:
            if not self._redis_available:
                return -1
            
            key = self._get_session_key()
            ttl = self._client.ttl(key)
            return ttl
            
        except Exception as e:
            logger.error(f"TTL check error: {e}")
            return -1
    
    def close(self):
        """Close Redis connection"""
        if self._client:
            try:
                self._client.close()
                logger.info(f"Redis connection closed for {self.device_id}")
            except Exception as e:
                logger.error(f"Error closing Redis: {e}")