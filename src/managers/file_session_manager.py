"""
File-based session manager implementation following the established architecture patterns.
"""
import json
import os
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path

from interfaces.session_interfaces import SessionManagerComposite


class FileSessionManager(SessionManagerComposite):
    """File-based implementation of session management following established patterns."""
    
    def __init__(self, sessions_dir: str = "./sessions"):
        self.sessions_dir = Path(sessions_dir)
        self.sessions_dir.mkdir(exist_ok=True)
        
    def _get_session_file(self, session_id: str) -> Path:
        """Get the file path for a session."""
        return self.sessions_dir / f"{session_id}.json"
    
    def session_exists(self, session_id: str, user_id: str = None) -> bool:
        """Check if a session exists."""
        return self._get_session_file(session_id).exists()
    
    def create_session(self, session_id: str, user_id: str, container_data: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """Create a new session with container data."""
        session_data = {
            "session_id": session_id,
            "user_id": user_id,
            "title": kwargs.get("title", f"Session {session_id[:8]}"),
            "description": kwargs.get("description"),
            "created_at": datetime.now().isoformat(),
            "last_accessed": datetime.now().isoformat(),
            "container_data": container_data,
            "chat_history": [],
            "status": "active",
            "preview_url": kwargs.get("preview_url"),
            "preview_base64": kwargs.get("preview_base64")
        }
        
        session_file = self._get_session_file(session_id)
        with open(session_file, 'w') as f:
            json.dump(session_data, f, indent=2)
        
        print(f"📝 Created session {session_id} with container {container_data.get('sandbox_id', 'unknown')}")
        return session_data
    
    def load_session(self, session_id: str, user_id: str = None) -> Optional[Dict[str, Any]]:
        """Load existing session data."""
        session_file = self._get_session_file(session_id)
        
        if not session_file.exists():
            print(f"❌ Session {session_id} not found")
            return None
        
        try:
            with open(session_file, 'r') as f:
                session_data = json.load(f)
            
            # Update last accessed time
            session_data["last_accessed"] = datetime.now().isoformat()
            self.save_session(session_id, session_data, user_id)
            
            print(f"📖 Loaded session {session_id} with {len(session_data.get('chat_history', []))} messages")
            return session_data
            
        except (json.JSONDecodeError, KeyError) as e:
            print(f"❌ Error loading session {session_id}: {e}")
            return None
    
    def save_session(self, session_id: str, session_data: Dict[str, Any], user_id: str = None) -> bool:
        """Save session data to file."""
        try:
            session_file = self._get_session_file(session_id)
            session_data["last_accessed"] = datetime.now().isoformat()
            
            with open(session_file, 'w') as f:
                json.dump(session_data, f, indent=2)
            
            return True
            
        except Exception as e:
            print(f"❌ Error saving session {session_id}: {e}")
            return False
    
    def list_sessions(self, user_id: str = None, **kwargs) -> List[Dict[str, Any]]:
        """List all sessions with basic info."""
        sessions = []
        
        for session_file in self.sessions_dir.glob("*.json"):
            try:
                with open(session_file, 'r') as f:
                    session_data = json.load(f)
                
                # Filter by user_id if provided
                if user_id and session_data.get("user_id") != user_id:
                    continue
                
                sessions.append({
                    "session_id": session_data["session_id"],
                    "title": session_data.get("title", f"Session {session_data['session_id'][:8]}"),
                    "description": session_data.get("description"),
                    "created_at": session_data["created_at"],
                    "last_accessed": session_data["last_accessed"],
                    "status": session_data.get("status", "unknown"),
                    "message_count": len(session_data.get("chat_history", [])),
                    "container_id": session_data.get("container_data", {}).get("sandbox_id", "unknown"),
                    "preview_url": session_data.get("preview_url"),
                    "preview_base64": session_data.get("preview_base64")
                })
                
            except Exception as e:
                print(f"❌ Error reading session file {session_file}: {e}")
                continue
        
        # Sort by last accessed time (most recent first)
        sessions.sort(key=lambda x: x["last_accessed"], reverse=True)
        return sessions
    
    def delete_session(self, session_id: str, user_id: str = None) -> bool:
        """Delete a session."""
        try:
            session_file = self._get_session_file(session_id)
            if session_file.exists():
                session_file.unlink()
                print(f"🗑️ Deleted session {session_id}")
                return True
            return False
        except Exception as e:
            print(f"❌ Error deleting session {session_id}: {e}")
            return False
    
    def add_to_chat_history(self, session_id: str, user_id: str, role: str, content: str, message_type: str = "chat") -> bool:
        """Add a message to the session's chat history."""
        session_data = self.load_session(session_id, user_id)
        if not session_data:
            return False
        
        message = {
            "role": role,
            "content": content,
            "message_type": message_type,
            "timestamp": datetime.now().isoformat(),
            "id": str(uuid.uuid4())
        }
        
        session_data["chat_history"].append(message)
        return self.save_session(session_id, session_data, user_id)
    
    def get_chat_history(self, session_id: str, user_id: str = None) -> List[Dict[str, Any]]:
        """Get the chat history for a session."""
        session_data = self.load_session(session_id, user_id)
        if not session_data:
            return []
        
        return session_data.get("chat_history", [])
    
    def clear_chat_history(self, session_id: str, user_id: str = None) -> bool:
        """Clear chat history for a session."""
        session_data = self.load_session(session_id, user_id)
        if not session_data:
            return False
        
        session_data["chat_history"] = []
        return self.save_session(session_id, session_data, user_id)
    
    def update_container_data(self, session_id: str, container_data: Dict[str, Any], user_id: str = None) -> bool:
        """Update container information for a session."""
        session_data = self.load_session(session_id, user_id)
        if not session_data:
            return False
        
        session_data["container_data"].update(container_data)
        return self.save_session(session_id, session_data, user_id)
    
    def get_container_data(self, session_id: str, user_id: str = None) -> Optional[Dict[str, Any]]:
        """Get container data for a session."""
        session_data = self.load_session(session_id, user_id)
        if not session_data:
            return None
        
        return session_data.get("container_data")
    
    def update_session_preview(self, session_id: str, user_id: str, preview_url: str = None, preview_base64: str = None) -> bool:
        """Update session preview image."""
        session_data = self.load_session(session_id, user_id)
        if not session_data:
            return False
        
        if preview_url is not None:
            session_data["preview_url"] = preview_url
        if preview_base64 is not None:
            session_data["preview_base64"] = preview_base64
        
        return self.save_session(session_id, session_data, user_id)
    
    def get_session_preview(self, session_id: str, user_id: str = None) -> Optional[Dict[str, str]]:
        """Get session preview data."""
        session_data = self.load_session(session_id, user_id)
        if not session_data:
            return None
        
        return {
            "preview_url": session_data.get("preview_url"),
            "preview_base64": session_data.get("preview_base64")
        }