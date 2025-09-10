"""
Abstract base classes for message handlers using Strategy Pattern.
"""
import sys
import os
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from fastapi import WebSocket

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from models.message import Message, MessageType


class MessageHandler(ABC):
    """Abstract base class for handling different message types."""
    
    @abstractmethod
    async def handle(
        self, 
        message_data: Dict[str, Any], 
        session_id: str, 
        connection_id: str,
        websocket: WebSocket,
        **kwargs
    ) -> Optional[Dict[str, Any]]:
        """Handle a specific message type."""
        pass

    @abstractmethod
    def can_handle(self, message_type: str) -> bool:
        """Check if this handler can process the given message type."""
        pass
