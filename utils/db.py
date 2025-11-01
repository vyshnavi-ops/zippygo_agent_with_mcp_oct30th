"""
Database utilities for ZippyGo V1+ Multi-Room Architecture.
DynamoDB-based storage for scalable multi-room sessions.
SECURITY: Excludes sensitive payment information (card numbers, expiry, CVV).
"""

import os
from datetime import datetime
from typing import Dict, Any, Optional
import logging
from decimal import Decimal

logger = logging.getLogger("zippy.db")

# V1+ Enhancement: Force DynamoDB mode for multi-room architecture
# Always use DynamoDB for device-based context isolation
from .dynamodb import (
    init_dynamodb, save_response_to_db as dynamo_save_response,
    save_session_context as dynamo_save_session, load_session_context as dynamo_load_session
)
USE_DYNAMODB = True

logger.info("Using DynamoDB for V1+ multi-room architecture")


async def init_db(connection_string: str = None):
    """Initialize database - DynamoDB for V1+ multi-room architecture."""
    await init_dynamodb()
    logger.info("✅ DynamoDB initialized for V1+ multi-room architecture")


async def save_response_to_db(
    response: Dict[str, Any], 
    session_id: str, 
    tool_name: Optional[str] = None,
    execution_time: Optional[float] = None,
    db_path: str = None  # Kept for compatibility, ignored
):
    """Save tool response to DynamoDB (excludes sensitive payment data)."""
    try:
        await dynamo_save_response(response, session_id, tool_name, execution_time)
        logger.debug(f"Response saved for session {session_id}, tool: {tool_name}")
    except Exception as e:
        logger.error(f"Failed to save response: {e}")
        # Don't raise - non-critical operation


async def save_session_context(
    session_id: str,
    device_id: str,      # NEW: Primary isolation key  
    room_name: str,      # NEW: Room tracking
    booking_context: Dict[str, Any],
    user_preferences: Dict[str, Any] = None,
    participant_id: str = None,  # Kept for compatibility
    user_id: Optional[str] = None,  # Kept for compatibility
    db_path: str = None  # db_path kept for compatibility but ignored
):
    """Save or update session context with device-based isolation (excludes sensitive payment data)."""
    try:
        # V1+ Enhancement: Device-based context isolation
        await dynamo_save_session(session_id, room_name or "default", device_id, booking_context, user_preferences)
        logger.info(f"✅ Session context saved for device {device_id} in room {room_name}")
    except Exception as e:
        logger.error(f"Failed to save context for device {device_id}: {e}")


async def load_session_context(device_id: str) -> Dict[str, Any]:
    """Load session context by device_id for room isolation."""
    try:
        # Load by device_id for room isolation
        session_data = await dynamo_load_session(device_id)
        if session_data:
            logger.info(f"✅ Session context loaded for device {device_id}")
            return session_data
        else:
            logger.info(f"No existing context found for device {device_id}")
            return {}
    except Exception as e:
        logger.error(f"Failed to load context for device {device_id}: {e}")
        return {}


async def save_user_details(session_id: str, user_details: Dict[str, Any],
                           db_path: str = None):  # db_path kept for compatibility but ignored
    """Save user details to DynamoDB (excludes sensitive payment information)."""
    try:
        from .dynamodb import get_dynamodb_client
        client = await get_dynamodb_client()
        
        # Save to user_details table
        if not client.user_details_table:
            client.user_details_table = client.dynamodb.Table(client.user_details_table_name)
        
        # Sanitize sensitive data
        sanitized_details = client._sanitize_payment_data(user_details)
        
        item = {
            'session_id': session_id,
            'user_details': sanitized_details,
            'email': sanitized_details.get('email', ''),
            'phone': sanitized_details.get('phone', ''),
            'created_at': datetime.now().isoformat(),
            'last_updated': datetime.now().isoformat(),
            'ttl': int(datetime.now().timestamp() + (30 * 24 * 60 * 60))  # 30 days TTL
        }
        
        client.user_details_table.put_item(Item=item)
        logger.info(f"✅ User details saved to DynamoDB table {client.user_details_table_name} for session {session_id}")
        logger.debug(f"Saved user details: {sanitized_details}")
        
    except Exception as e:
        logger.error(f"❌ Failed to save user details to DynamoDB: {e}")
        # Don't raise - this is non-critical


async def load_user_details(session_id: str, 
                           db_path: str = None) -> Optional[Dict[str, Any]]:  # db_path kept for compatibility but ignored
    """Load user details from DynamoDB."""
    try:
        from .dynamodb import get_dynamodb_client
        client = await get_dynamodb_client()
        
        if not client.user_details_table:
            client.user_details_table = client.dynamodb.Table(client.user_details_table_name)
        
        response = client.user_details_table.get_item(Key={'session_id': session_id})
        
        if 'Item' in response:
            logger.info(f"✅ User details loaded from DynamoDB for session {session_id}")
            return response['Item'].get('user_details', {})
        else:
            logger.info(f"No user details found in DynamoDB for session {session_id}")
            return None
            
    except Exception as e:
        logger.error(f"❌ Failed to load user details from DynamoDB: {e}")
        return None


async def get_recent_responses(session_id: str, limit: int = 10,
                              db_path: str = None) -> list:  # db_path kept for compatibility but ignored
    """Get recent responses for a session from DynamoDB."""
    # For V1+, implement DynamoDB query if needed
    logger.info("Recent responses query for V1+ architecture")
    return []  # Placeholder - implement if needed


async def cleanup_old_data(days_old: int = 30, db_path: str = None):
    """Clean up old data from DynamoDB."""
    # DynamoDB uses TTL for automatic cleanup
    logger.info("DynamoDB uses TTL for automatic cleanup")


# Additional functions for enhanced functionality
async def save_booking_details_to_db(session_id: str, booking_data: Dict[str, Any]):
    """Save complete booking details to DynamoDB (excludes sensitive payment data)."""
    try:
        from .dynamodb import get_dynamodb_client
        client = await get_dynamodb_client()
        
        # Save to bookings table
        if not client.bookings_table:
            client.bookings_table = client.dynamodb.Table(client.bookings_table_name)
        
        # Sanitize sensitive payment data
        sanitized_booking = client._sanitize_payment_data(booking_data)
        
        # Generate booking reference if not provided
        booking_reference = sanitized_booking.get('booking_reference') or f"ZG{int(datetime.now().timestamp())}"
        
        item = {
            'booking_reference': booking_reference,
            'session_id': session_id,
            'booking_data': sanitized_booking,
            'passenger_count': sanitized_booking.get('passenger_count', 1),
            'total_amount': sanitized_booking.get('total_amount', 0),
            'currency': sanitized_booking.get('currency', 'USD'),
            'booking_status': sanitized_booking.get('status', 'confirmed'),
            'flight_details': sanitized_booking.get('flight_details', {}),
            'passenger_details': sanitized_booking.get('passenger_details', []),
            'created_at': datetime.now().isoformat(),
            'ttl': int(datetime.now().timestamp() + (365 * 24 * 60 * 60))  # 1 year TTL for bookings
        }
        
        client.bookings_table.put_item(Item=item)
        logger.info(f"✅ Booking details saved to DynamoDB table {client.bookings_table_name}: {booking_reference} for session {session_id}")
        logger.debug(f"Saved booking data keys: {list(sanitized_booking.keys())}")
        
        return booking_reference
        
    except Exception as e:
        logger.error(f"❌ Failed to save booking details to DynamoDB: {e}")
        # Don't raise - this is non-critical
        return None


async def get_booking_by_reference_from_db(booking_reference: str) -> Optional[Dict[str, Any]]:
    """Get booking details by reference number from DynamoDB."""
    try:
        from .dynamodb import get_dynamodb_client
        client = await get_dynamodb_client()
        
        if not client.bookings_table:
            client.bookings_table = client.dynamodb.Table(client.bookings_table_name)
        
        response = client.bookings_table.get_item(Key={'booking_reference': booking_reference})
        
        if 'Item' in response:
            logger.info(f"✅ Booking retrieved from DynamoDB: {booking_reference}")
            return response['Item'].get('booking_data', {})
        else:
            logger.info(f"No booking found for reference: {booking_reference}")
            return None
            
    except Exception as e:
        logger.error(f"❌ Failed to retrieve booking from DynamoDB: {e}")
        return None


async def search_bookings_in_db(email: str = None, phone: str = None, limit: int = 10) -> list:
    """Search bookings by user email or phone in DynamoDB."""
    try:
        from .dynamodb import get_dynamodb_client
        client = await get_dynamodb_client()
        
        if not client.user_details_table or not client.bookings_table:
            client.user_details_table = client.dynamodb.Table(client.user_details_table_name)
            client.bookings_table = client.dynamodb.Table(client.bookings_table_name)
        
        bookings = []
        
        if email:
            # Search by email in user_details table first
            response = client.user_details_table.query(
                IndexName='email-index',
                KeyConditionExpression='email = :email',
                ExpressionAttributeValues={':email': email},
                Limit=limit
            )
            
            # Get bookings for found sessions
            for item in response.get('Items', []):
                session_id = item['session_id']
                booking_response = client.bookings_table.query(
                    IndexName='session-index',
                    KeyConditionExpression='session_id = :session_id',
                    ExpressionAttributeValues={':session_id': session_id}
                )
                bookings.extend(booking_response.get('Items', []))
        
        logger.info(f"✅ Found {len(bookings)} bookings for search criteria")
        return bookings[:limit]
        
    except Exception as e:
        logger.error(f"❌ Failed to search bookings in DynamoDB: {e}")
        return []