"""
DynamoDB utilities for ZippyGo v2 Multi-Room Architecture.
Scalable storage for multi-room sessions with proper context isolation.
"""

import boto3
import os
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List
import json
import logging
from decimal import Decimal
from botocore.exceptions import ClientError


logger = logging.getLogger("zippy.dynamodb")


class DynamoDBClient:
    """DynamoDB client for ZippyGo v2 multi-room architecture."""
    
    def __init__(self, region_name: str = None, table_prefix: str = "zippygo_v2"):
        self.region_name = region_name or os.getenv("AWS_REGION", "us-east-1")
        self.table_prefix = table_prefix
        self.dynamodb = boto3.resource('dynamodb', region_name=self.region_name)
        
        # Table names
        self.sessions_table_name = f"{table_prefix}_sessions"
        self.responses_table_name = f"{table_prefix}_responses"
        self.user_details_table_name = f"{table_prefix}_user_details"
        self.bookings_table_name = f"{table_prefix}_bookings"
        
        # Table references
        self.sessions_table = None
        self.responses_table = None
        self.user_details_table = None
        self.bookings_table = None
    
    async def initialize_tables(self):
        """Initialize DynamoDB tables with proper indexes."""
        try:
            # Sessions table
            await self._create_sessions_table()
            
            # Responses table
            await self._create_responses_table()
            
            # User details table
            await self._create_user_details_table()
            
            # Bookings table
            await self._create_bookings_table()
            
            logger.info("✅ All DynamoDB tables initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize DynamoDB tables: {e}")
            raise
    
    async def _create_sessions_table(self):
        """Create sessions table for multi-room context isolation."""
        try:
            self.sessions_table = self.dynamodb.create_table(
                TableName=self.sessions_table_name,
                KeySchema=[
                    {
                        'AttributeName': 'session_id',
                        'KeyType': 'HASH'
                    }
                ],
                AttributeDefinitions=[
                    {
                        'AttributeName': 'session_id',
                        'AttributeType': 'S'
                    },
                    {
                        'AttributeName': 'room_name',
                        'AttributeType': 'S'
                    },
                    {
                        'AttributeName': 'device_id',
                        'AttributeType': 'S'
                    }
                ],
                GlobalSecondaryIndexes=[
                    {
                        'IndexName': 'room-index',
                        'KeySchema': [
                            {
                                'AttributeName': 'room_name',
                                'KeyType': 'HASH'
                            }
                        ],
                        'Projection': {
                            'ProjectionType': 'ALL'
                        }
                    },
                    {
                        'IndexName': 'device-index',
                        'KeySchema': [
                            {
                                'AttributeName': 'device_id',
                                'KeyType': 'HASH'
                            }
                        ],
                        'Projection': {
                            'ProjectionType': 'ALL'
                        }
                    }
                ],
                BillingMode='PAY_PER_REQUEST'
            )
            
            # Wait for table to be created
            self.sessions_table.wait_until_exists()
            logger.info(f"✅ Created sessions table: {self.sessions_table_name}")
            
        except ClientError as e:
            if e.response['Error']['Code'] == 'ResourceInUseException':
                # Table already exists
                self.sessions_table = self.dynamodb.Table(self.sessions_table_name)
                logger.info(f"✅ Using existing sessions table: {self.sessions_table_name}")
            else:
                raise
    
    async def _create_responses_table(self):
        """Create responses table for conversation history."""
        try:
            self.responses_table = self.dynamodb.create_table(
                TableName=self.responses_table_name,
                KeySchema=[
                    {
                        'AttributeName': 'session_id',
                        'KeyType': 'HASH'
                    },
                    {
                        'AttributeName': 'timestamp',
                        'KeyType': 'RANGE'
                    }
                ],
                AttributeDefinitions=[
                    {
                        'AttributeName': 'session_id',
                        'AttributeType': 'S'
                    },
                    {
                        'AttributeName': 'timestamp',
                        'AttributeType': 'N'
                    }
                ],
                BillingMode='PAY_PER_REQUEST'
            )
            
            self.responses_table.wait_until_exists()
            logger.info(f"✅ Created responses table: {self.responses_table_name}")
            
        except ClientError as e:
            if e.response['Error']['Code'] == 'ResourceInUseException':
                self.responses_table = self.dynamodb.Table(self.responses_table_name)
                logger.info(f"✅ Using existing responses table: {self.responses_table_name}")
            else:
                raise
    
    async def _create_user_details_table(self):
        """Create user details table."""
        try:
            self.user_details_table = self.dynamodb.create_table(
                TableName=self.user_details_table_name,
                KeySchema=[
                    {
                        'AttributeName': 'session_id',
                        'KeyType': 'HASH'
                    }
                ],
                AttributeDefinitions=[
                    {
                        'AttributeName': 'session_id',
                        'AttributeType': 'S'
                    },
                    {
                        'AttributeName': 'email',
                        'AttributeType': 'S'
                    }
                ],
                GlobalSecondaryIndexes=[
                    {
                        'IndexName': 'email-index',
                        'KeySchema': [
                            {
                                'AttributeName': 'email',
                                'KeyType': 'HASH'
                            }
                        ],
                        'Projection': {
                            'ProjectionType': 'ALL'
                        }
                    }
                ],
                BillingMode='PAY_PER_REQUEST'
            )
            
            self.user_details_table.wait_until_exists()
            logger.info(f"✅ Created user details table: {self.user_details_table_name}")
            
        except ClientError as e:
            if e.response['Error']['Code'] == 'ResourceInUseException':
                self.user_details_table = self.dynamodb.Table(self.user_details_table_name)
                logger.info(f"✅ Using existing user details table: {self.user_details_table_name}")
            else:
                raise
    
    async def _create_bookings_table(self):
        """Create bookings table."""
        try:
            self.bookings_table = self.dynamodb.create_table(
                TableName=self.bookings_table_name,
                KeySchema=[
                    {
                        'AttributeName': 'booking_reference',
                        'KeyType': 'HASH'
                    }
                ],
                AttributeDefinitions=[
                    {
                        'AttributeName': 'booking_reference',
                        'AttributeType': 'S'
                    },
                    {
                        'AttributeName': 'session_id',
                        'AttributeType': 'S'
                    }
                ],
                GlobalSecondaryIndexes=[
                    {
                        'IndexName': 'session-index',
                        'KeySchema': [
                            {
                                'AttributeName': 'session_id',
                                'KeyType': 'HASH'
                            }
                        ],
                        'Projection': {
                            'ProjectionType': 'ALL'
                        }
                    }
                ],
                BillingMode='PAY_PER_REQUEST'
            )
            
            self.bookings_table.wait_until_exists()
            logger.info(f"✅ Created bookings table: {self.bookings_table_name}")
            
        except ClientError as e:
            if e.response['Error']['Code'] == 'ResourceInUseException':
                self.bookings_table = self.dynamodb.Table(self.bookings_table_name)
                logger.info(f"✅ Using existing bookings table: {self.bookings_table_name}")
            else:
                raise
    
    async def save_session_context(self, session_id: str, room_name: str, device_id: str, 
                                  booking_context: Dict[str, Any], user_preferences: Dict[str, Any] = None):
        """Save session context with room isolation."""
        try:
            if not self.sessions_table:
                self.sessions_table = self.dynamodb.Table(self.sessions_table_name)
            
            # Sanitize sensitive data
            sanitized_context = self._sanitize_payment_data(booking_context)
            
            item = {
                'session_id': session_id,
                'room_name': room_name,
                'device_id': device_id,
                'booking_context': sanitized_context,
                'user_preferences': user_preferences or {},
                'created_at': datetime.now(timezone.utc).isoformat(),
                'last_updated': datetime.now(timezone.utc).isoformat(),
                'ttl': int((datetime.now(timezone.utc).timestamp() + 86400))  # 24 hour TTL
            }
            
            self.sessions_table.put_item(Item=item)
            logger.debug(f"Saved session context for {session_id}")
            
        except Exception as e:
            logger.error(f"Failed to save session context: {e}")
    
    async def load_session_context(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Load session context."""
        try:
            if not self.sessions_table:
                self.sessions_table = self.dynamodb.Table(self.sessions_table_name)
            
            response = self.sessions_table.get_item(Key={'session_id': session_id})
            
            if 'Item' in response:
                return {
                    'room_name': response['Item'].get('room_name'),
                    'device_id': response['Item'].get('device_id'),
                    'booking_context': response['Item'].get('booking_context', {}),
                    'user_preferences': response['Item'].get('user_preferences', {})
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to load session context: {e}")
            return None
    
    async def save_response(self, response: Dict[str, Any], session_id: str, 
                           tool_name: Optional[str] = None, execution_time: Optional[float] = None):
        """Save tool response."""
        try:
            if not self.responses_table:
                self.responses_table = self.dynamodb.Table(self.responses_table_name)
            
            # Sanitize response data
            sanitized_response = self._sanitize_payment_data(response)
            
            item = {
                'session_id': session_id,
                'timestamp': int(datetime.now(timezone.utc).timestamp()),
                'tool_name': tool_name,
                'response_data': sanitized_response,
                'success': response.get('success', False),
                'execution_time': execution_time,
                'ttl': int((datetime.now(timezone.utc).timestamp() + 604800))  # 7 day TTL
            }
            
            self.responses_table.put_item(Item=item)
            logger.debug(f"Saved response for session {session_id}")
            
        except Exception as e:
            logger.error(f"Failed to save response: {e}")
    
    def _sanitize_payment_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Remove sensitive payment information from data before storing and convert floats to Decimal."""
        if not isinstance(data, dict):
            return self._convert_floats_to_decimal(data)
        
        # List of sensitive keys that should never be stored
        sensitive_keys = {
            "card_number", "cardnumber", "card_num", "cc_number",
            "expiry_month", "expiry_year", "exp_month", "exp_year", 
            "expiration_month", "expiration_year",
            "cvv", "cvc", "cvv2", "cid", "security_code",
            "card_details", "payment_details"
        }
        
        sanitized = {}
        
        for key, value in data.items():
            # Skip sensitive keys entirely
            if key.lower() in sensitive_keys:
                continue
                
            # For nested dictionaries, recursively sanitize
            if isinstance(value, dict):
                sanitized[key] = self._sanitize_payment_data(value)
            # For lists, sanitize each item
            elif isinstance(value, list):
                sanitized[key] = [
                    self._sanitize_payment_data(item) if isinstance(item, dict) else self._convert_floats_to_decimal(item)
                    for item in value
                ]
            else:
                sanitized[key] = self._convert_floats_to_decimal(value)
        
        return sanitized
    
    def _convert_floats_to_decimal(self, value):
        """Convert float values to Decimal for DynamoDB compatibility."""
        if isinstance(value, float):
            return Decimal(str(value))
        elif isinstance(value, dict):
            return {k: self._convert_floats_to_decimal(v) for k, v in value.items()}
        elif isinstance(value, list):
            return [self._convert_floats_to_decimal(item) for item in value]
        else:
            return value


# Global DynamoDB client instance
_dynamodb_client = None


async def get_dynamodb_client() -> DynamoDBClient:
    """Get or create DynamoDB client instance."""
    global _dynamodb_client
    if _dynamodb_client is None:
        table_prefix = os.getenv("DYNAMODB_TABLE_PREFIX", "zippygo_v2")
        _dynamodb_client = DynamoDBClient(table_prefix=table_prefix)
        await _dynamodb_client.initialize_tables()
    return _dynamodb_client


async def init_dynamodb():
    """Initialize DynamoDB for v2 multi-room architecture."""
    global _dynamodb_client
    table_prefix = os.getenv("DYNAMODB_TABLE_PREFIX", "zippygo_v2")
    _dynamodb_client = DynamoDBClient(table_prefix=table_prefix)
    await _dynamodb_client.initialize_tables()
    logger.info("✅ DynamoDB initialized for v2 multi-room architecture")


# Wrapper functions for compatibility with existing code
async def save_response_to_db(response: Dict[str, Any], session_id: str, 
                             tool_name: Optional[str] = None,
                             execution_time: Optional[float] = None):
    """Save tool response to DynamoDB."""
    client = await get_dynamodb_client()
    await client.save_response(response, session_id, tool_name, execution_time)


async def save_session_context(session_id: str, room_name: str, device_id: str,
                              booking_context: Dict[str, Any],
                              user_preferences: Dict[str, Any] = None):
    """Save session context to DynamoDB."""
    client = await get_dynamodb_client()
    await client.save_session_context(session_id, room_name, device_id, booking_context, user_preferences)


async def load_session_context(session_id: str) -> Optional[Dict[str, Any]]:
    """Load session context from DynamoDB."""
    client = await get_dynamodb_client()
    return await client.load_session_context(session_id)