"""
S3 Storage for Conversation History and Audio Files
Future-ready implementation for archival requirements
"""
import json
import logging
from typing import Dict, Any, Optional
from datetime import datetime
import boto3
from botocore.exceptions import BotoCoreError, ClientError

from utils.config import get_s3_config

logger = logging.getLogger(__name__)

class S3ConversationStorage:
    """
    S3-based storage for conversation transcripts and audio files
    """
    
    def __init__(self):
        self.config = get_s3_config()
        self._client = None
        
        if self.config.enabled:
            try:
                self._client = boto3.client('s3', region_name=self.config.region)
                logger.info("✅ S3 storage initialized")
            except Exception as e:
                logger.error(f"S3 initialization failed: {e}")
    
    async def save_conversation(
        self, 
        device_id: str, 
        conversation_data: Dict[str, Any]
    ) -> Optional[str]:
        """
        Save conversation transcript to S3
        
        Returns:
            S3 object key if successful, None otherwise
        """
        if not self.config.enabled or not self._client:
            logger.debug("S3 storage disabled - skipping conversation save")
            return None
        
        try:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            key = f"{self.config.conversations_prefix}{device_id}/{timestamp}.json"
            
            payload = {
                "device_id": device_id,
                "timestamp": datetime.utcnow().isoformat(),
                "conversation": conversation_data
            }
            
            self._client.put_object(
                Bucket=self.config.bucket_name,
                Key=key,
                Body=json.dumps(payload, default=str),
                ContentType='application/json',
                ServerSideEncryption='AES256'
            )
            
            logger.info(f"📝 Conversation saved to S3: {key}")
            return key
            
        except (BotoCoreError, ClientError) as e:
            logger.error(f"S3 conversation save error: {e}")
            return None
    
    async def save_audio(
        self, 
        device_id: str, 
        audio_data: bytes,
        audio_type: str = "input"  # "input" or "output"
    ) -> Optional[str]:
        """
        Save audio file to S3
        
        Returns:
            S3 object key if successful, None otherwise
        """
        if not self.config.enabled or not self._client:
            return None
        
        try:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S%f")
            key = f"{self.config.audio_prefix}{device_id}/{audio_type}_{timestamp}.wav"
            
            self._client.put_object(
                Bucket=self.config.bucket_name,
                Key=key,
                Body=audio_data,
                ContentType='audio/wav',
                ServerSideEncryption='AES256'
            )
            
            logger.debug(f"🎤 Audio saved to S3: {key}")
            return key
            
        except (BotoCoreError, ClientError) as e:
            logger.error(f"S3 audio save error: {e}")
            return None