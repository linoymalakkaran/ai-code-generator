"""
WebSocket message processor using Command Pattern.
"""
import sys
import os
import json
import time
from typing import Dict, Any
from fastapi import WebSocket

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from factories.handler_factory import MessageHandlerFactory
from managers.connection_manager import ConnectionManager
from models.message import MessageType


class WebSocketProcessor:
    """Processes WebSocket messages using the Command Pattern."""
    
    def __init__(self, handler_factory: MessageHandlerFactory, connection_manager: ConnectionManager):
        self.handler_factory = handler_factory
        self.connection_manager = connection_manager

    async def process_message(
        self, 
        websocket: WebSocket, 
        session_id: str, 
        connection_id: str, 
        message_data: Dict[str, Any]
    ):
        """Process a WebSocket message by delegating to appropriate handler."""
        message_type = message_data.get("type")
        
        if not message_type:
            await websocket.send_text(json.dumps({
                "type": "error",
                "message": "Message type is required"
            }))
            return

        # Check if session is busy processing another request (only for USER messages)
        if message_type == MessageType.USER.value and self.connection_manager.is_session_busy(session_id):
            print(f"⏳ Session {session_id} is busy, sending error response")
            await websocket.send_text(json.dumps({
                "type": "error",
                "message": "Session is busy processing another request. Please wait.",
                "from_connection": connection_id
            }))
            return

        # Set session as busy ONLY for USER messages (AI processing)
        if message_type == MessageType.USER.value:
            print(f"🔒 Setting session {session_id} as busy for AI processing")
            self.connection_manager.set_session_busy(session_id, True)
            
            # Broadcast to other tabs that this session is now busy
            await self.connection_manager.broadcast_to_session({
                "type": MessageType.TAB_SYNC.value,
                "data": {"action": "session_busy", "busy": True},
                "session_id": session_id
            }, session_id, sender_connection=connection_id)

        try:
            # Get appropriate handler and process message
            handler = self.handler_factory.get_handler(message_type)
            await handler.handle(
                message_data=message_data.get("data", {}),
                session_id=session_id,
                connection_id=connection_id,
                websocket=websocket
            )
            
        except ValueError as e:
            print(f"❓ Unknown message type for session {session_id}: {message_type}")
            await websocket.send_text(json.dumps({
                "type": "error", 
                "message": f"Unknown message type: {message_type}"
            }))
        except Exception as e:
            print(f"❌ Error processing message for session {session_id}: {e}")
            import traceback
            traceback.print_exc()
            await websocket.send_text(json.dumps({
                "type": "error",
                "message": f"Error processing message: {str(e)}"
            }))
        finally:
            # Always unlock session when done
            if message_type == MessageType.USER.value:
                print(f"🔓 Unlocking session: {session_id}")
                self.connection_manager.set_session_busy(session_id, False)
                
                # Broadcast to other tabs that session is no longer busy
                await self.connection_manager.broadcast_to_session({
                    "type": "session_busy",
                    "busy": False,
                    "message": "Session is now available"
                }, session_id, sender_connection=connection_id)
