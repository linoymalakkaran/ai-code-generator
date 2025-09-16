"""
Concurrent message handlers for async WebSocket message processing.
"""
import sys
import os
import time
import logging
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
from services.concurrent_agent_service import concurrent_agent_service
from managers.concurrent_connection_manager import concurrent_connection_manager
from celery_config import TASK_PRIORITY_HIGH, TASK_PRIORITY_NORMAL, TASK_PRIORITY_LOW

logger = logging.getLogger(__name__)


class ConcurrentInitHandler(MessageHandler):
    """Handler for INIT messages with concurrent support."""
    
    def __init__(self, agent_service: AgentService, connection_manager: concurrent_connection_manager):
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
        
        try:
            # Initialize session with user authentication context
            exists = await self.agent_service.init(session_id, user_id, jwt_token=jwt_token)
            data = self.agent_service.get_session_data(session_id)
            data["exists"] = exists
            
            # Get connection count from concurrent connection manager
            data["connection_count"] = self.connection_manager.get_session_connection_count(session_id)
            data["user_count"] = self.connection_manager.get_session_user_count(session_id)
            
            # Add chat history to the response for existing sessions
            if exists:
                chat_history = await self.agent_service.session_manager.get_chat_history(session_id, user_id)
                data["chat_history"] = chat_history
                print(f"📖 Loaded {len(chat_history)} messages from session history")
            else:
                data["chat_history"] = []
            
            # Get user's queue status
            queue_status = await concurrent_agent_service.get_user_queue_status(user_id)
            data["queue_status"] = queue_status
            
            response = Message.new(
                MessageType.INIT,
                session_id=session_id,
                data=data,
            ).to_dict()
            
            print(f"📤 Sending INIT response to session {session_id}: {response}")
            await self.connection_manager.send_to_user(session_id, user_id, response)
            
            # Notify other users about new connection
            await self.connection_manager.send_to_session(
                session_id,
                {
                    "type": "session_connection_update",
                    "connection_count": self.connection_manager.get_session_connection_count(session_id),
                    "user_count": self.connection_manager.get_session_user_count(session_id),
                    "message": f"New connection to session {session_id}"
                },
                exclude_user=user_id
            )
            
        except Exception as e:
            logger.error(f"Error in INIT handler for session {session_id}: {e}")
            error_response = Message.new(
                MessageType.ERROR,
                {"error": "Initialization failed", "message": str(e)},
                session_id=session_id
            ).to_dict()
            await self.connection_manager.send_to_user(session_id, user_id, error_response)


class ConcurrentUserHandler(MessageHandler):
    """Handler for USER messages with async processing."""
    
    def __init__(self, agent_service: AgentService, connection_manager: concurrent_connection_manager):
        self.agent_service = agent_service
        self.connection_manager = connection_manager
        self.concurrent_agent = concurrent_agent_service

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
        print(f"👤 Message data: {message_data}")
        
        try:
            user_id = message_data.get("user_id")
            user_text = message_data["text"]
            attached_files = message_data.get("attachedFiles", [])
            
            # Check if user is already busy
            if self.connection_manager.is_user_busy(user_id):
                busy_response = Message.new(
                    MessageType.ERROR,
                    {
                        "error": "User busy",
                        "message": "You have other requests being processed. Please wait.",
                        "queue_status": await self.concurrent_agent.get_user_queue_status(user_id)
                    },
                    session_id=session_id
                ).to_dict()
                await self.connection_manager.send_to_user(session_id, user_id, busy_response)
                return
            
            # Record message for rate limiting
            self.connection_manager.record_message(user_id, session_id)
            
            # Broadcast user message to other users immediately
            await self.connection_manager.send_to_session(
                session_id,
                {
                    "type": "user_message_sync",
                    "data": {
                        "text": user_text,
                        "attachedFiles": attached_files,
                        "timestamp": time.time(),
                        "from_connection": connection_id,
                        "user_id": user_id
                    }
                },
                exclude_user=user_id
            )
            
            # Get JWT token from message data
            jwt_token = message_data.get("jwt_token")
            
            # Enqueue task for async processing
            task_id = await self.concurrent_agent.send_feedback_async(
                session_id=session_id,
                user_id=user_id,
                feedback=user_text,
                attached_files=attached_files,
                priority=TASK_PRIORITY_HIGH,  # User feedback is high priority
                jwt_token=jwt_token
            )
            
            print(f"📤 Enqueued feedback task {task_id} for user {user_id} in session {session_id}")
            
        except Exception as e:
            logger.error(f"Error in USER handler for session {session_id}: {e}")
            error_response = Message.new(
                MessageType.ERROR,
                {"error": "Failed to process request", "message": str(e)},
                session_id=session_id
            ).to_dict()
            await self.connection_manager.send_to_user(session_id, user_id, error_response)


class ConcurrentChatHandler(MessageHandler):
    """Handler for CHAT_MODE messages with async processing."""
    
    def __init__(self, agent_service: AgentService, connection_manager: concurrent_connection_manager):
        self.agent_service = agent_service
        self.connection_manager = connection_manager
        self.concurrent_agent = concurrent_agent_service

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
        
        try:
            user_id = message_data.get("user_id")
            user_text = message_data["text"]
            attached_files = message_data.get("attachedFiles", [])
            
            # Check if user is already busy
            if self.connection_manager.is_user_busy(user_id):
                busy_response = Message.new(
                    MessageType.ERROR,
                    {
                        "error": "User busy",
                        "message": "You have other requests being processed. Please wait.",
                        "queue_status": await self.concurrent_agent.get_user_queue_status(user_id)
                    },
                    session_id=session_id
                ).to_dict()
                await self.connection_manager.send_to_user(session_id, user_id, busy_response)
                return
            
            # Record message for rate limiting
            self.connection_manager.record_message(user_id, session_id)
            
            # Broadcast user message to other users immediately
            await self.connection_manager.send_to_session(
                session_id,
                {
                    "type": "chat_message_sync",
                    "data": {
                        "text": user_text,
                        "attachedFiles": attached_files,
                        "timestamp": time.time(),
                        "from_connection": connection_id,
                        "user_id": user_id,
                        "mode": "chat"
                    }
                },
                exclude_user=user_id
            )
            
            # Enqueue task for async processing
            task_id = await self.concurrent_agent.send_chat_message_async(
                session_id=session_id,
                user_id=user_id,
                message=user_text,
                attached_files=attached_files,
                priority=TASK_PRIORITY_NORMAL  # Chat messages are normal priority
            )
            
            print(f"📤 Enqueued chat task {task_id} for user {user_id} in session {session_id}")
            
        except Exception as e:
            logger.error(f"Error in CHAT_MODE handler for session {session_id}: {e}")
            error_response = Message.new(
                MessageType.ERROR,
                {"error": "Failed to process chat message", "message": str(e)},
                session_id=session_id
            ).to_dict()
            await self.connection_manager.send_to_user(session_id, user_id, error_response)


class ConcurrentLoadCodeHandler(MessageHandler):
    """Handler for LOAD_CODE messages."""
    
    def __init__(self, agent_service: AgentService, connection_manager: concurrent_connection_manager):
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
        
        try:
            user_id = message_data.get("user_id")
            code_map = await self.agent_service.load_code(session_id)
            
            response = Message.new(
                MessageType.LOAD_CODE, 
                code_map,
                session_id=session_id
            ).to_dict()
            
            await self.connection_manager.send_to_user(session_id, user_id, response)
            
            # Broadcast code load to other users
            await self.connection_manager.send_to_session(
                session_id,
                {
                    "type": "code_loaded_sync",
                    "data": code_map,
                    "from_connection": connection_id,
                    "user_id": user_id
                },
                exclude_user=user_id
            )
            
        except Exception as e:
            logger.error(f"Error in LOAD_CODE handler for session {session_id}: {e}")
            error_response = Message.new(
                MessageType.ERROR,
                {"error": "Failed to load code", "message": str(e)},
                session_id=session_id
            ).to_dict()
            await self.connection_manager.send_to_user(session_id, user_id, error_response)


class ConcurrentSaveFilesHandler(MessageHandler):
    """Handler for SAVE_FILES messages."""
    
    def __init__(self, agent_service: AgentService, connection_manager: concurrent_connection_manager):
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
        
        try:
            user_id = message_data.get("user_id")
            files = message_data["files"]
            print(f"💾 Saving {len(files)} files for session: {session_id}")
            
            # Broadcast file save to other users immediately
            await self.connection_manager.send_to_session(
                session_id,
                {
                    "type": "files_saving_sync",
                    "data": {
                        "files": list(files.keys()),
                        "count": len(files),
                        "from_connection": connection_id,
                        "user_id": user_id
                    }
                },
                exclude_user=user_id
            )
            
            # Save files to Docker container
            result = await self.agent_service.edit_code(session_id, files)
            
            response = Message.new(
                MessageType.SAVE_FILES, 
                {
                    "status": "success",
                    "message": f"Files saved successfully to session {session_id}",
                    "session_id": session_id
                },
                session_id=session_id
            ).to_dict()
            
            print(f"📤 Sending SAVE_FILES response to session {session_id}: {response}")
            await self.connection_manager.send_to_user(session_id, user_id, response)
            
            # Broadcast successful save to other users
            await self.connection_manager.send_to_session(
                session_id,
                {
                    "type": "files_saved_sync",
                    "data": {
                        "files": list(files.keys()),
                        "count": len(files),
                        "status": "success",
                        "from_connection": connection_id,
                        "user_id": user_id
                    }
                },
                exclude_user=user_id
            )
            
        except Exception as e:
            logger.error(f"Error in SAVE_FILES handler for session {session_id}: {e}")
            error_response = Message.new(
                MessageType.ERROR,
                {"error": "Failed to save files", "message": str(e)},
                session_id=session_id
            ).to_dict()
            await self.connection_manager.send_to_user(session_id, user_id, error_response)


class TaskStatusHandler(MessageHandler):
    """Handler for task status requests."""
    
    def __init__(self, connection_manager: concurrent_connection_manager):
        self.connection_manager = connection_manager
        self.concurrent_agent = concurrent_agent_service

    def can_handle(self, message_type: str) -> bool:
        return message_type == "task_status"

    async def handle(
        self, 
        message_data: Dict[str, Any], 
        session_id: str, 
        connection_id: str,
        websocket: WebSocket,
        **kwargs
    ) -> Optional[Dict[str, Any]]:
        print(f"📊 Processing TASK_STATUS message for session: {session_id}")
        
        try:
            user_id = message_data.get("user_id")
            task_id = message_data.get("task_id")
            
            if task_id:
                # Get specific task status
                status = await self.concurrent_agent.get_task_status(task_id, user_id)
                response = Message.new(
                    MessageType.TASK_STATUS,
                    {"task_status": status},
                    session_id=session_id
                ).to_dict()
            else:
                # Get user's queue status
                queue_status = await self.concurrent_agent.get_user_queue_status(user_id)
                response = Message.new(
                    MessageType.TASK_STATUS,
                    {"queue_status": queue_status},
                    session_id=session_id
                ).to_dict()
            
            await self.connection_manager.send_to_user(session_id, user_id, response)
            
        except Exception as e:
            logger.error(f"Error in TASK_STATUS handler for session {session_id}: {e}")
            error_response = Message.new(
                MessageType.ERROR,
                {"error": "Failed to get task status", "message": str(e)},
                session_id=session_id
            ).to_dict()
            await self.connection_manager.send_to_user(session_id, user_id, error_response)


class CancelTaskHandler(MessageHandler):
    """Handler for task cancellation requests."""
    
    def __init__(self, connection_manager: concurrent_connection_manager):
        self.connection_manager = connection_manager
        self.concurrent_agent = concurrent_agent_service

    def can_handle(self, message_type: str) -> bool:
        return message_type == "cancel_task"

    async def handle(
        self, 
        message_data: Dict[str, Any], 
        session_id: str, 
        connection_id: str,
        websocket: WebSocket,
        **kwargs
    ) -> Optional[Dict[str, Any]]:
        print(f"❌ Processing CANCEL_TASK message for session: {session_id}")
        
        try:
            user_id = message_data.get("user_id")
            task_id = message_data.get("task_id")
            
            if not task_id:
                error_response = Message.new(
                    MessageType.ERROR,
                    {"error": "Task ID required", "message": "Please provide a task ID to cancel"},
                    session_id=session_id
                ).to_dict()
                await self.connection_manager.send_to_user(session_id, user_id, error_response)
                return
            
            # Cancel the task
            success = await self.concurrent_agent.cancel_task(task_id, user_id)
            
            if success:
                response = Message.new(
                    MessageType.TASK_STATUS,
                    {
                        "task_id": task_id,
                        "status": "cancelled",
                        "message": "Task has been cancelled successfully"
                    },
                    session_id=session_id
                ).to_dict()
            else:
                response = Message.new(
                    MessageType.ERROR,
                    {
                        "error": "Failed to cancel task",
                        "message": "Task could not be cancelled or does not belong to you"
                    },
                    session_id=session_id
                ).to_dict()
            
            await self.connection_manager.send_to_user(session_id, user_id, response)
            
        except Exception as e:
            logger.error(f"Error in CANCEL_TASK handler for session {session_id}: {e}")
            error_response = Message.new(
                MessageType.ERROR,
                {"error": "Failed to cancel task", "message": str(e)},
                session_id=session_id
            ).to_dict()
            await self.connection_manager.send_to_user(session_id, user_id, error_response)
