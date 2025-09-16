"""
Factory for creating message handlers using Factory Pattern.
"""
import sys
import os
from typing import Dict, List

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from handlers.base_handler import MessageHandler
from handlers.concurrent_message_handlers import (
    ConcurrentInitHandler, ConcurrentUserHandler, ConcurrentChatHandler, 
    ConcurrentLoadCodeHandler, ConcurrentSaveFilesHandler
)
from services.agent_service import AgentService
from managers.concurrent_connection_manager import concurrent_connection_manager


class MessageHandlerFactory:
    """Factory class for creating message handlers."""
    
    def __init__(self, agent_service: AgentService, connection_manager: concurrent_connection_manager):
        self.agent_service = agent_service
        self.connection_manager = connection_manager
        self._handlers: List[MessageHandler] = []
        self._initialize_handlers()

    def _initialize_handlers(self):
        """Initialize all available message handlers."""
        self._handlers = [
            ConcurrentInitHandler(self.agent_service, self.connection_manager),
            ConcurrentUserHandler(self.agent_service, self.connection_manager),
            ConcurrentChatHandler(self.agent_service, self.connection_manager),
            ConcurrentLoadCodeHandler(self.agent_service, self.connection_manager),
            ConcurrentSaveFilesHandler(self.agent_service, self.connection_manager),
        ]

    def get_handler(self, message_type: str) -> MessageHandler:
        """Get the appropriate handler for a message type."""
        for handler in self._handlers:
            if handler.can_handle(message_type):
                return handler
        
        raise ValueError(f"No handler found for message type: {message_type}")

    def get_all_handlers(self) -> List[MessageHandler]:
        """Get all available handlers."""
        return self._handlers.copy()
