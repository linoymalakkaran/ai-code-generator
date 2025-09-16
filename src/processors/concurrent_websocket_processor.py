"""
Concurrent WebSocket message processor for handling multiple users simultaneously.
"""
import sys
import os
import json
import time
import logging
from typing import Dict, Any
from fastapi import WebSocket

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from factories.handler_factory import MessageHandlerFactory
from managers.concurrent_connection_manager import concurrent_connection_manager
from models.message import MessageType

logger = logging.getLogger(__name__)


class ConcurrentWebSocketProcessor:
    """Processes WebSocket messages with concurrent user support."""
    
    def __init__(self, handler_factory: MessageHandlerFactory):
        self.handler_factory = handler_factory
        self.connection_manager = concurrent_connection_manager

    async def process_message(
        self, 
        websocket: WebSocket, 
        session_id: str, 
        connection_id: str, 
        user_id: str,
        message_data: Dict[str, Any]
    ):
        """Process a WebSocket message by delegating to appropriate handler."""
        message_type = message_data.get("type")
        
        if not message_type:
            error_response = {
                "type": "error",
                "message": "Message type is required",
                "timestamp": time.time()
            }
            await websocket.send_text(json.dumps(error_response))
            return

        # Check rate limits for the user
        if not await self.connection_manager.check_rate_limit(user_id, session_id):
            rate_limit_response = {
                "type": "error",
                "message": "Rate limit exceeded. Please wait before making another request.",
                "timestamp": time.time()
            }
            await websocket.send_text(json.dumps(rate_limit_response))
            return

        # Record message for rate limiting
        self.connection_manager.record_message(user_id, session_id)

        # Update last activity for this connection to prevent cleanup during long tasks
        self.connection_manager.update_connection_activity(connection_id)

        # Check if user is already busy (for AI processing messages)
        if message_type in [MessageType.USER.value, MessageType.CHAT_MODE.value]:
            if self.connection_manager.is_user_busy(user_id):
                busy_response = {
                    "type": "error",
                    "message": "You have other requests being processed. Please wait.",
                    "timestamp": time.time(),
                    "user_busy": True
                }
                await websocket.send_text(json.dumps(busy_response))
                return

        try:
            # Get appropriate handler and process message
            print(f"🔍 Looking for handler for message type: {message_type}")
            handler = self.handler_factory.get_handler(message_type)
            if not handler:
                print(f"❌ No handler found for message type: {message_type}")
                unknown_response = {
                    "type": "error",
                    "message": f"Unknown message type: {message_type}",
                    "timestamp": time.time()
                }
                await websocket.send_text(json.dumps(unknown_response))
                return
            else:
                print(f"✅ Found handler: {type(handler).__name__} for message type: {message_type}")

            # Extract the data section for the handler
            handler_data = message_data.get("data", {})
            
            # Add user context to handler data
            handler_data["user_id"] = user_id
            handler_data["session_id"] = session_id
            handler_data["connection_id"] = connection_id

            # Process message with handler
            await handler.handle(
                message_data=handler_data,
                session_id=session_id,
                connection_id=connection_id,
                websocket=websocket,
                user_id=user_id
            )
            
        except Exception as e:
            logger.error(f"Error processing message for session {session_id}, user {user_id}: {e}")
            import traceback
            traceback.print_exc()
            
            error_response = {
                "type": "error",
                "message": f"Error processing message: {str(e)}",
                "timestamp": time.time()
            }
            await websocket.send_text(json.dumps(error_response))

    async def handle_connection(
        self,
        websocket: WebSocket,
        session_id: str,
        user_id: str,
        metadata: Dict[str, Any] = None
    ) -> str:
        """Handle new WebSocket connection."""
        try:
            # Connect user to session
            connection_id = await self.connection_manager.connect_user(
                websocket, session_id, user_id, metadata
            )
            
            logger.info(f"User {user_id} connected to session {session_id} with connection {connection_id}")
            return connection_id
            
        except Exception as e:
            logger.error(f"Error handling connection for user {user_id} in session {session_id}: {e}")
            raise

    async def handle_disconnection(
        self,
        session_id: str,
        user_id: str,
        connection_id: str
    ):
        """Handle WebSocket disconnection."""
        try:
            # Disconnect user from session
            self.connection_manager.disconnect_user(session_id, user_id, connection_id)
            
            # Notify other users about disconnection
            await self.connection_manager.send_to_session(
                session_id,
                {
                    "type": "user_disconnected",
                    "data": {
                        "user_id": user_id,
                        "connection_id": connection_id,
                        "timestamp": time.time()
                    }
                },
                exclude_user=user_id
            )
            
            logger.info(f"User {user_id} disconnected from session {session_id} (connection {connection_id})")
            
        except Exception as e:
            logger.error(f"Error handling disconnection for user {user_id} in session {session_id}: {e}")

    async def broadcast_to_session(
        self,
        message: Dict[str, Any],
        session_id: str,
        exclude_user: str = None,
        exclude_connection: str = None
    ) -> int:
        """Broadcast message to all users in a session."""
        try:
            return await self.connection_manager.send_to_session(
                session_id, message, exclude_user, exclude_connection
            )
        except Exception as e:
            logger.error(f"Error broadcasting to session {session_id}: {e}")
            return 0

    async def send_to_user(
        self,
        message: Dict[str, Any],
        session_id: str,
        user_id: str,
        exclude_connection: str = None
    ) -> bool:
        """Send message to specific user in session."""
        try:
            return await self.connection_manager.send_to_user(
                session_id, user_id, message, exclude_connection
            )
        except Exception as e:
            logger.error(f"Error sending to user {user_id} in session {session_id}: {e}")
            return False

    def get_session_stats(self, session_id: str) -> Dict[str, Any]:
        """Get statistics for a session."""
        try:
            return {
                "session_id": session_id,
                "user_count": self.connection_manager.get_session_user_count(session_id),
                "connection_count": self.connection_manager.get_session_connection_count(session_id),
                "active_tasks": self.connection_manager.get_session_task_count(session_id),
                "is_busy": self.connection_manager.is_session_busy(session_id)
            }
        except Exception as e:
            logger.error(f"Error getting session stats for {session_id}: {e}")
            return {"error": str(e)}

    def get_user_stats(self, user_id: str) -> Dict[str, Any]:
        """Get statistics for a user."""
        try:
            return {
                "user_id": user_id,
                "active_tasks": self.connection_manager.get_user_task_count(user_id),
                "is_busy": self.connection_manager.is_user_busy(user_id)
            }
        except Exception as e:
            logger.error(f"Error getting user stats for {user_id}: {e}")
            return {"error": str(e)}

    def get_global_stats(self) -> Dict[str, Any]:
        """Get global connection statistics."""
        try:
            return self.connection_manager.get_connection_stats()
        except Exception as e:
            logger.error(f"Error getting global stats: {e}")
            return {"error": str(e)}
