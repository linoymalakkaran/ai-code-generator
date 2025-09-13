"""
Connection manager for WebSocket connections.
"""
import sys
import os
import json
import uuid
from typing import Dict
from fastapi import WebSocket

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from models.message import Message, MessageType


class ConnectionManager:
    """Manages WebSocket connections for multiple sessions."""
    
    def __init__(self):
        self.active_connections: Dict[str, Dict[str, WebSocket]] = {}  # session_id -> {connection_id: websocket}
        self.session_locks: Dict[str, bool] = {}

    async def connect(self, websocket: WebSocket, session_id: str) -> str:
        """Connect a WebSocket to a session and return connection ID."""
        # Note: WebSocket is already accepted by FastAPI during authentication
        # No need to call websocket.accept() again as it causes ASGI protocol violation
        
        # Generate unique connection ID for this tab
        connection_id = str(uuid.uuid4())
        
        # Initialize session connections dict if needed
        if session_id not in self.active_connections:
            self.active_connections[session_id] = {}
        
        # Add this connection to the session
        self.active_connections[session_id][connection_id] = websocket
        self.session_locks.setdefault(session_id, False)
        
        print(f"✅ WebSocket connected for session: {session_id}, connection: {connection_id}")
        print(f"📊 Session {session_id} now has {len(self.active_connections[session_id])} active connections")
        
        return connection_id

    def disconnect(self, session_id: str, connection_id: str = None):
        """Disconnect a WebSocket from a session."""
        if session_id in self.active_connections:
            if connection_id and connection_id in self.active_connections[session_id]:
                del self.active_connections[session_id][connection_id]
                print(f"❌ WebSocket disconnected for session: {session_id}, connection: {connection_id}")
            else:
                # Disconnect all connections for session (fallback)
                self.active_connections[session_id].clear()
                print(f"❌ All WebSocket connections disconnected for session: {session_id}")
            
            # Clean up empty session
            if not self.active_connections[session_id]:
                del self.active_connections[session_id]
                if session_id in self.session_locks:
                    del self.session_locks[session_id]
                print(f"🧹 Cleaned up empty session: {session_id}")
            else:
                print(f"📊 Session {session_id} still has {len(self.active_connections[session_id])} active connections")

    async def send_message(self, message: dict, session_id: str, exclude_connection: str = None) -> bool:
        """Send message to all connections for a session, optionally excluding one."""
        if session_id not in self.active_connections:
            return False
        
        connections = self.active_connections[session_id]
        successful_sends = 0
        failed_connections = []
        
        for connection_id, websocket in connections.items():
            # Skip excluded connection (useful when broadcasting from one tab)
            if exclude_connection and connection_id == exclude_connection:
                continue
                
            try:
                await websocket.send_text(json.dumps(message))
                successful_sends += 1
            except Exception as e:
                print(f"Error sending message to {session_id}:{connection_id}: {e}")
                failed_connections.append(connection_id)
        
        # Remove failed connections
        for failed_connection in failed_connections:
            self.disconnect(session_id, failed_connection)
        
        print(f"📤 Sent message to {successful_sends}/{len(connections)} connections for session {session_id}")
        return successful_sends > 0

    async def broadcast_to_session(self, message: dict, session_id: str, sender_connection: str = None) -> bool:
        """Broadcast a message to all tabs in a session except the sender."""
        return await self.send_message(message, session_id, exclude_connection=sender_connection)

    def is_session_busy(self, session_id: str) -> bool:
        """Check if a session is currently busy processing a request."""
        return self.session_locks.get(session_id, False)
    
    def set_session_busy(self, session_id: str, busy: bool):
        """Set the busy state for a session."""
        self.session_locks[session_id] = busy

    def get_session_connection_count(self, session_id: str) -> int:
        """Get number of active connections for a session."""
        return len(self.active_connections.get(session_id, {}))
