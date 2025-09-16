"""
Message handlers for different WebSocket message types.
"""
import sys
import os
import time
from typing import Dict, Any, Optional
from fastapi import WebSocket

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from handlers.base_handler import MessageHandler
from models.message import Message, MessageType
from services.agent_service import AgentService
from managers.connection_manager import ConnectionManager


class InitHandler(MessageHandler):
    """Handler for INIT messages."""
    
    def __init__(self, agent_service: AgentService, connection_manager: ConnectionManager):
        self.agent_service = agent_service
        self.connection_manager = connection_manager

    def can_handle(self, message_type: str) -> bool:
        return message_type == MessageType.INIT.value

    async def handle(
        self, 
        message_data: Dict[str, Any], 
        session_id: str, 
        connection_id: str,
        websocket: WebSocket,
        **kwargs
    ) -> Optional[Dict[str, Any]]:
        print(f"🚀 Processing INIT message for session: {session_id}")
        user_id = message_data.get("user_id")
        jwt_token = message_data.get("jwt_token")
        
        # Initialize session with user authentication context
        exists = await self.agent_service.init(session_id, user_id, jwt_token=jwt_token)
        data = self.agent_service.get_session_data(session_id)
        data["exists"] = exists
        data["connection_count"] = self.connection_manager.get_session_connection_count(session_id)
        
        # Add chat history to the response for existing sessions
        if exists:
            chat_history = await self.agent_service.session_manager.get_chat_history(session_id, user_id)
            data["chat_history"] = chat_history
            print(f"📖 Loaded {len(chat_history)} messages from session history")
        else:
            data["chat_history"] = []
        
        response = Message.new(
            MessageType.INIT,
            session_id=session_id,
            data=data,
        ).to_dict()
        
        print(f"📤 Sending INIT response to session {session_id}: {response}")
        await self.connection_manager.send_message(response, session_id)
        
        # Notify other tabs about new connection
        await self.connection_manager.broadcast_to_session({
            "type": "session_connection_update",
            "connection_count": self.connection_manager.get_session_connection_count(session_id),
            "message": f"New tab connected to session {session_id}"
        }, session_id, sender_connection=connection_id)


class UserHandler(MessageHandler):
    """Handler for USER messages."""
    
    def __init__(self, agent_service: AgentService, connection_manager: ConnectionManager):
        self.agent_service = agent_service
        self.connection_manager = connection_manager

    def can_handle(self, message_type: str) -> bool:
        return message_type == MessageType.USER.value

    async def handle(
        self, 
        message_data: Dict[str, Any], 
        session_id: str, 
        connection_id: str,
        websocket: WebSocket,
        **kwargs
    ) -> Optional[Dict[str, Any]]:
        print(f"👤 Processing USER message for session: {session_id}")
        
        # Extract text and attached files
        user_text = message_data["text"]
        attached_files = message_data.get("attachedFiles", [])
        
        # Broadcast user message to other tabs immediately
        await self.connection_manager.broadcast_to_session({
            "type": "user_message_sync",
            "data": {
                "text": user_text,
                "attachedFiles": attached_files,
                "timestamp": time.time(),
                "from_connection": connection_id
            }
        }, session_id, sender_connection=connection_id)
        
        async for response in self.agent_service.send_feedback(
            session_id=session_id,
            feedback=user_text,
            attached_files=attached_files,
            user_id=message_data.get("user_id")
        ):
            print(f"📤 Sending response to session {session_id}: {response}")
            success = await self.connection_manager.send_message(response, session_id)
            if not success:
                print(f"❌ Failed to send message to session {session_id}")
                break


class ChatHandler(MessageHandler):
    """Handler for CHAT_MODE messages."""
    
    def __init__(self, agent_service: AgentService, connection_manager: ConnectionManager):
        self.agent_service = agent_service
        self.connection_manager = connection_manager

    def can_handle(self, message_type: str) -> bool:
        return message_type == MessageType.CHAT_MODE.value

    async def handle(
        self, 
        message_data: Dict[str, Any], 
        session_id: str, 
        connection_id: str,
        websocket: WebSocket,
        **kwargs
    ) -> Optional[Dict[str, Any]]:
        print(f"💬 Processing CHAT_MODE message for session: {session_id}")
        
        # Extract text and attached files
        user_text = message_data["text"]
        attached_files = message_data.get("attachedFiles", [])
        
        # Broadcast user message to other tabs immediately
        await self.connection_manager.broadcast_to_session({
            "type": "chat_message_sync",
            "data": {
                "text": user_text,
                "attachedFiles": attached_files,
                "timestamp": time.time(),
                "from_connection": connection_id,
                "mode": "chat"
            }
        }, session_id, sender_connection=connection_id)
        
        async for response in self.agent_service.send_chat_message(
            session_id=session_id,
            message=user_text,
            attached_files=attached_files,
            user_id=message_data.get("user_id")
        ):
            print(f"💬 Sending chat response to session {session_id}: {response}")
            success = await self.connection_manager.send_message(response, session_id)
            if not success:
                print(f"❌ Failed to send chat message to session {session_id}")
                break


class LoadCodeHandler(MessageHandler):
    """Handler for LOAD_CODE messages."""
    
    def __init__(self, agent_service: AgentService, connection_manager: ConnectionManager):
        self.agent_service = agent_service
        self.connection_manager = connection_manager

    def can_handle(self, message_type: str) -> bool:
        return message_type == MessageType.LOAD_CODE.value

    async def handle(
        self, 
        message_data: Dict[str, Any], 
        session_id: str, 
        connection_id: str,
        websocket: WebSocket,
        **kwargs
    ) -> Optional[Dict[str, Any]]:
        print(f"📁 Processing LOAD_CODE message for session: {session_id}")
        code_map = await self.agent_service.load_code(session_id)
        response = Message.new(MessageType.LOAD_CODE, code_map).to_dict()
        await self.connection_manager.send_message(response, session_id)
        
        # Broadcast code load to other tabs
        await self.connection_manager.broadcast_to_session({
            "type": "code_loaded_sync",
            "data": code_map,
            "from_connection": connection_id
        }, session_id, sender_connection=connection_id)


class SaveFilesHandler(MessageHandler):
    """Handler for SAVE_FILES messages."""
    
    def __init__(self, agent_service: AgentService, connection_manager: ConnectionManager):
        self.agent_service = agent_service
        self.connection_manager = connection_manager

    def can_handle(self, message_type: str) -> bool:
        return message_type == MessageType.SAVE_FILES.value

    async def handle(
        self, 
        message_data: Dict[str, Any], 
        session_id: str, 
        connection_id: str,
        websocket: WebSocket,
        **kwargs
    ) -> Optional[Dict[str, Any]]:
        print(f"💾 Processing SAVE_FILES message for session: {session_id}")
        files = message_data["files"]
        print(f"💾 Saving {len(files)} files for session: {session_id}")
        
        # Broadcast file save to other tabs immediately
        await self.connection_manager.broadcast_to_session({
            "type": "files_saving_sync",
            "data": {
                "files": list(files.keys()),
                "count": len(files),
                "from_connection": connection_id
            }
        }, session_id, sender_connection=connection_id)
        
        # Save files to Docker container
        result = await self.agent_service.edit_code(session_id, files)
        
        response = Message.new(MessageType.SAVE_FILES, {
            "status": "success",
            "message": f"Files saved successfully to session {session_id}",
            "session_id": session_id
        }).to_dict()
        
        print(f"📤 Sending SAVE_FILES response to session {session_id}: {response}")
        await self.connection_manager.send_message(response, session_id)
        
        # Broadcast successful save to other tabs
        await self.connection_manager.broadcast_to_session({
            "type": "files_saved_sync",
            "data": {
                "files": list(files.keys()),
                "count": len(files),
                "status": "success",
                "from_connection": connection_id
            }
        }, session_id, sender_connection=connection_id)
