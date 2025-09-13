"""
FastAPI routes for WebSocket connections.
"""
import sys
import os
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from processors.websocket_processor import WebSocketProcessor
from managers.connection_manager import ConnectionManager
from services.agent_service import AgentService
from factories.handler_factory import MessageHandlerFactory
from utils.websocket_auth import websocket_auth

router = APIRouter(tags=["websocket"])

# Initialize services and processors
agent_service = AgentService()
connection_manager = ConnectionManager()
handler_factory = MessageHandlerFactory(agent_service, connection_manager)
websocket_processor = WebSocketProcessor(handler_factory, connection_manager)


@router.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """WebSocket endpoint for real-time communication with authentication required."""
    print(f"🔌 WebSocket connection request for session: {session_id}")
    print(f"🔌 WebSocket URL: {websocket.url}")
    print(f"🔌 Headers: {dict(websocket.headers)}")
    
    connection_id = None  # Initialize to handle errors before connection establishment
    
    try:
        # Extract and validate user authentication BEFORE accepting the connection
        auth_result = websocket_auth.extract_user_from_websocket(websocket, return_token=True)
        
        if not auth_result or not auth_result[0] or not auth_result[0].get("id"):
            # Authentication failed - accept and close with error
            await websocket.accept()
            print(f"❌ WebSocket authentication failed for session: {session_id}")
            await websocket.close(code=4001, reason="Authentication required")
            return
        
        user_info, jwt_token = auth_result
        user_id = user_info["id"]
        print(f"✅ WebSocket authenticated for user: {user_id}, session: {session_id}")
        print(f"🔐 JWT token available: {'Yes' if jwt_token else 'No (test mode)'}")
        
        # Accept the WebSocket connection after authentication passes
        await websocket.accept()
        
        # Now connect through the connection manager
        connection_id = await connection_manager.connect(websocket, session_id)
        print(f"✅ WebSocket connected successfully for session: {session_id}, connection: {connection_id}, user: {user_id}")
        
        while True:
            print(f"📡 Waiting for message from session: {session_id}, connection: {connection_id}")
            data = await websocket.receive_text()
            print(f"📥 Received raw data for session {session_id}: {data}")
            msg = json.loads(data)
            print(f"📥 Parsed message for session {session_id}: {msg}")
            
            # Add authenticated user info to message
            msg["user_id"] = user_id
            msg["user_info"] = user_info
            msg["jwt_token"] = jwt_token  # Add JWT token for RLS operations
            
            # Also add user_id and jwt_token to the data section for handlers
            if "data" not in msg:
                msg["data"] = {}
            msg["data"]["user_id"] = user_id
            msg["data"]["jwt_token"] = jwt_token
            
            # Process message using the WebSocket processor
            await websocket_processor.process_message(websocket, session_id, connection_id, msg)
                    
    except WebSocketDisconnect:
        print(f"🔌 WebSocket disconnected for session: {session_id}, connection: {connection_id}")
        if connection_id:
            connection_manager.disconnect(session_id, connection_id)
            
            # Notify other tabs about disconnection
            await connection_manager.broadcast_to_session({
                "type": "session_connection_update",
                "connection_count": connection_manager.get_session_connection_count(session_id),
                "message": f"Tab disconnected from session {session_id}"
            }, session_id)
        
    except Exception as e:
        print(f"❌ WebSocket error for session {session_id}, connection {connection_id}: {e}")
        import traceback
        traceback.print_exc()
        if connection_id:
            connection_manager.disconnect(session_id, connection_id)
            connection_manager.set_session_busy(session_id, False)
