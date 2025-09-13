"""
Session management interfaces following the established architecture patterns.
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from datetime import datetime


class SessionManagerInterface(ABC):
    """Abstract base interface for session management operations."""
    
    @abstractmethod
    def session_exists(self, session_id: str, user_id: str = None) -> bool:
        """Check if a session exists."""
        pass
    
    @abstractmethod
    def create_session(self, session_id: str, user_id: str, container_data: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """Create a new session with container data."""
        pass
    
    @abstractmethod
    def load_session(self, session_id: str, user_id: str = None) -> Optional[Dict[str, Any]]:
        """Load existing session data."""
        pass
    
    @abstractmethod
    def save_session(self, session_id: str, session_data: Dict[str, Any], user_id: str = None) -> bool:
        """Save session data."""
        pass
    
    @abstractmethod
    def list_sessions(self, user_id: str = None, **kwargs) -> List[Dict[str, Any]]:
        """List sessions for a user."""
        pass
    
    @abstractmethod
    def delete_session(self, session_id: str, user_id: str = None) -> bool:
        """Delete a session."""
        pass


class ChatHistoryManagerInterface(ABC):
    """Abstract base interface for chat history management."""
    
    @abstractmethod
    def add_to_chat_history(self, session_id: str, user_id: str, role: str, content: str, message_type: str = "chat") -> bool:
        """Add a message to chat history."""
        pass
    
    @abstractmethod
    def get_chat_history(self, session_id: str, user_id: str = None) -> List[Dict[str, Any]]:
        """Get chat history for a session."""
        pass
    
    @abstractmethod
    def clear_chat_history(self, session_id: str, user_id: str = None) -> bool:
        """Clear chat history for a session."""
        pass


class SessionContainerManagerInterface(ABC):
    """Abstract base interface for session container management."""
    
    @abstractmethod
    def update_container_data(self, session_id: str, container_data: Dict[str, Any], user_id: str = None) -> bool:
        """Update container information for a session."""
        pass
    
    @abstractmethod
    def get_container_data(self, session_id: str, user_id: str = None) -> Optional[Dict[str, Any]]:
        """Get container data for a session."""
        pass


class SessionPreviewManagerInterface(ABC):
    """Abstract base interface for session preview management."""
    
    @abstractmethod
    def update_session_preview(self, session_id: str, user_id: str, preview_url: str = None, preview_base64: str = None) -> bool:
        """Update session preview image."""
        pass
    
    @abstractmethod
    def get_session_preview(self, session_id: str, user_id: str = None) -> Optional[Dict[str, str]]:
        """Get session preview data."""
        pass


class SessionManagerComposite(SessionManagerInterface, ChatHistoryManagerInterface, 
                              SessionContainerManagerInterface, SessionPreviewManagerInterface):
    """Composite interface combining all session management capabilities."""
    pass