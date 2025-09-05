import json
import os
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path

class SessionManager:
    """Manages persistent sessions with Docker containers and chat history"""
    
    def __init__(self, sessions_dir: str = "./sessions"):
        self.sessions_dir = Path(sessions_dir)
        self.sessions_dir.mkdir(exist_ok=True)
        
    def _get_session_file(self, session_id: str) -> Path:
        """Get the file path for a session"""
        return self.sessions_dir / f"{session_id}.json"
    
    def session_exists(self, session_id: str) -> bool:
        """Check if a session exists"""
        return self._get_session_file(session_id).exists()
    
    def create_session(self, session_id: str, container_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new session with container data"""
        session_data = {
            "session_id": session_id,
            "created_at": datetime.now().isoformat(),
            "last_accessed": datetime.now().isoformat(),
            "container_data": container_data,
            "chat_history": [],
            "status": "active"
        }
        
        session_file = self._get_session_file(session_id)
        with open(session_file, 'w') as f:
            json.dump(session_data, f, indent=2)
        
        print(f"📝 Created session {session_id} with container {container_data.get('sandbox_id', 'unknown')}")
        return session_data
    
    def load_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Load existing session data"""
        session_file = self._get_session_file(session_id)
        
        if not session_file.exists():
            print(f"❌ Session {session_id} not found")
            return None
        
        try:
            with open(session_file, 'r') as f:
                session_data = json.load(f)
            
            # Update last accessed time
            session_data["last_accessed"] = datetime.now().isoformat()
            self.save_session(session_id, session_data)
            
            print(f"📖 Loaded session {session_id} with {len(session_data.get('chat_history', []))} messages")
            return session_data
            
        except (json.JSONDecodeError, KeyError) as e:
            print(f"❌ Error loading session {session_id}: {e}")
            return None
    
    def save_session(self, session_id: str, session_data: Dict[str, Any]) -> bool:
        """Save session data to file"""
        try:
            session_file = self._get_session_file(session_id)
            session_data["last_accessed"] = datetime.now().isoformat()
            
            with open(session_file, 'w') as f:
                json.dump(session_data, f, indent=2)
            
            return True
            
        except Exception as e:
            print(f"❌ Error saving session {session_id}: {e}")
            return False
    
    def add_to_chat_history(self, session_id: str, role: str, content: str, message_type: str = "chat") -> bool:
        """Add a message to the session's chat history"""
        session_data = self.load_session(session_id)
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
        return self.save_session(session_id, session_data)
    
    def get_chat_history(self, session_id: str) -> List[Dict[str, Any]]:
        """Get the chat history for a session"""
        session_data = self.load_session(session_id)
        if not session_data:
            return []
        
        return session_data.get("chat_history", [])
    
    def update_container_data(self, session_id: str, container_data: Dict[str, Any]) -> bool:
        """Update container information for a session"""
        session_data = self.load_session(session_id)
        if not session_data:
            return False
        
        session_data["container_data"].update(container_data)
        return self.save_session(session_id, session_data)
    
    def get_container_data(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get container data for a session"""
        session_data = self.load_session(session_id)
        if not session_data:
            return None
        
        return session_data.get("container_data")
    
    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all sessions with basic info"""
        sessions = []
        
        for session_file in self.sessions_dir.glob("*.json"):
            try:
                with open(session_file, 'r') as f:
                    session_data = json.load(f)
                
                sessions.append({
                    "session_id": session_data["session_id"],
                    "created_at": session_data["created_at"],
                    "last_accessed": session_data["last_accessed"],
                    "status": session_data.get("status", "unknown"),
                    "message_count": len(session_data.get("chat_history", [])),
                    "container_id": session_data.get("container_data", {}).get("sandbox_id", "unknown")
                })
                
            except Exception as e:
                print(f"❌ Error reading session file {session_file}: {e}")
                continue
        
        # Sort by last accessed time (most recent first)
        sessions.sort(key=lambda x: x["last_accessed"], reverse=True)
        return sessions
    
    def cleanup_old_sessions(self, days: int = 7) -> int:
        """Clean up sessions older than specified days"""
        from datetime import datetime, timedelta
        
        cutoff_date = datetime.now() - timedelta(days=days)
        cleaned_count = 0
        
        for session_file in self.sessions_dir.glob("*.json"):
            try:
                with open(session_file, 'r') as f:
                    session_data = json.load(f)
                
                last_accessed = datetime.fromisoformat(session_data["last_accessed"])
                
                if last_accessed < cutoff_date:
                    session_file.unlink()  # Delete file
                    cleaned_count += 1
                    print(f"🗑️ Cleaned up old session: {session_data['session_id']}")
                    
            except Exception as e:
                print(f"❌ Error cleaning session file {session_file}: {e}")
                continue
        
        return cleaned_count
