"""
Factory for creating session managers using Factory Pattern.
"""
import os
from typing import Union
from interfaces.session_interfaces import SessionManagerComposite
from session_manager import SessionManager as FileSessionManager
from supabase_session_manager import SupabaseSessionManager


class SessionManagerFactory:
    """Factory class for creating session managers based on configuration."""
    
    @staticmethod
    def create_session_manager(use_supabase: bool = None, user_jwt_token: str = None) -> SessionManagerComposite:
        """
        Create the appropriate session manager based on configuration.
        
        Args:
            use_supabase: If True, use Supabase. If False, use file-based.
                         If None, check environment variable.
            user_jwt_token: JWT token for user authentication with RLS
        
        Returns:
            SessionManagerComposite: Configured session manager instance
        """
        if use_supabase is None:
            # Check environment variable or default to file-based for now (to show existing sessions)
            use_supabase = os.getenv("USE_SUPABASE_SESSIONS", "false").lower() == "true"
            
            # Also check if Supabase credentials are available
            supabase_url = os.getenv("SUPABASE_URL")
            supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
            
            if use_supabase and not (supabase_url and supabase_key):
                print("⚠️ Supabase credentials not found, falling back to file-based session manager")
                use_supabase = False
        
        if use_supabase:
            try:
                session_manager = SupabaseSessionManager(user_jwt_token=user_jwt_token)
                print(f"✅ Using Supabase session manager with {'user auth' if user_jwt_token else 'service role'}")
                return session_manager
            except Exception as e:
                print(f"❌ Failed to initialize Supabase session manager: {e}")
                print("🔄 Falling back to file-based session manager")
                use_supabase = False
        
        if not use_supabase:
            # Create a wrapper to make FileSessionManager compatible with the interface
            session_manager = FileSessionManagerAdapter()
            print("✅ Using file-based session manager")
            return session_manager
    
    @staticmethod
    def get_session_manager_type(session_manager: SessionManagerComposite) -> str:
        """Get the type of session manager being used."""
        if isinstance(session_manager, SupabaseSessionManager):
            return "supabase"
        elif isinstance(session_manager, FileSessionManagerAdapter):
            return "file"
        else:
            return "unknown"


class FileSessionManagerAdapter(SessionManagerComposite):
    """
    Adapter to make the existing FileSessionManager compatible with our interface.
    This allows for gradual migration from file-based to Supabase sessions.
    """
    
    def __init__(self):
        self._file_manager = FileSessionManager()
    
    # SessionManagerInterface methods
    def session_exists(self, session_id: str, user_id: str = None) -> bool:
        """Check if a session exists (file-based doesn't use user_id)."""
        return self._file_manager.session_exists(session_id)
    
    def create_session(self, session_id: str, user_id: str, container_data: dict, **kwargs) -> dict:
        """Create a new session."""
        return self._file_manager.create_session(session_id, container_data)
    
    def load_session(self, session_id: str, user_id: str = None) -> dict:
        """Load existing session data."""
        return self._file_manager.load_session(session_id)
    
    def save_session(self, session_id: str, session_data: dict, user_id: str = None) -> bool:
        """Save session data."""
        try:
            self._file_manager.save_session(session_id, session_data)
            return True
        except Exception:
            return False
    
    def list_sessions(self, user_id: str = None, **kwargs) -> list:
        """List sessions (file-based returns all sessions)."""
        return self._file_manager.list_sessions()
    
    def delete_session(self, session_id: str, user_id: str = None) -> bool:
        """Delete a session."""
        return self._file_manager.delete_session(session_id)
    
    # ChatHistoryManagerInterface methods
    def add_to_chat_history(self, session_id: str, user_id: str, role: str, content: str, message_type: str = "chat") -> bool:
        """Add a message to chat history."""
        try:
            self._file_manager.add_to_chat_history(session_id, {
                "role": role,
                "content": content,
                "message_type": message_type
            })
            return True
        except Exception:
            return False
    
    def get_chat_history(self, session_id: str, user_id: str = None) -> list:
        """Get chat history for a session."""
        return self._file_manager.get_chat_history(session_id)
    
    def clear_chat_history(self, session_id: str, user_id: str = None) -> bool:
        """Clear chat history for a session."""
        try:
            self._file_manager.clear_chat_history(session_id)
            return True
        except Exception:
            return False
    
    # SessionContainerManagerInterface methods
    def update_container_data(self, session_id: str, container_data: dict, user_id: str = None) -> bool:
        """Update container information for a session."""
        try:
            self._file_manager.update_container_data(session_id, container_data)
            return True
        except Exception:
            return False
    
    def get_container_data(self, session_id: str, user_id: str = None) -> dict:
        """Get container data for a session."""
        session = self._file_manager.load_session(session_id)
        return session.get("container_data", {}) if session else {}
    
    # SessionPreviewManagerInterface methods (not supported in file-based)
    def update_session_preview(self, session_id: str, user_id: str, preview_url: str = None, preview_base64: str = None) -> bool:
        """Update session preview image (not supported in file-based)."""
        print("⚠️ Session preview updates not supported in file-based session manager")
        return False
    
    def get_session_preview(self, session_id: str, user_id: str = None) -> dict:
        """Get session preview data (not supported in file-based)."""
        return None