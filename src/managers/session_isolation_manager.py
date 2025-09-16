"""
Session Isolation Manager for managing user-specific container allocation.
Simplified version that maintains async functionality without complex container management.
"""
import sys
import os
import uuid
import logging
from typing import Dict, Set, Optional, Any
from datetime import datetime

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

logger = logging.getLogger(__name__)


class SessionIsolationManager:
    """Simplified session isolation manager that maintains async functionality."""
    
    def __init__(self):
        # Simple session tracking without complex container management
        self.session_containers: Dict[str, str] = {}  # session_id -> container_id
        self.user_sessions: Dict[str, Set[str]] = {}  # user_id -> {session_ids}
        
        # Resource limits
        self.max_containers_per_user = 3
        self.max_sessions_per_user = 5
        
        logger.info("Session isolation manager initialized (simplified mode)")
    
    async def get_session_container(self, session_id: str, user_id: str) -> str:
        """Get or create a container for a session."""
        try:
            # Check if session already has a container
            if session_id in self.session_containers:
                return self.session_containers[session_id]
            
            # Check user limits
            user_session_count = len(self.user_sessions.get(user_id, set()))
            if user_session_count >= self.max_sessions_per_user:
                raise Exception(f"User {user_id} has reached maximum session limit")
            
            # Create a simple container ID (in a real implementation, this would create an actual container)
            container_id = f"session-{session_id}-{str(uuid.uuid4())[:8]}"
            
            # Track the session
            self.session_containers[session_id] = container_id
            if user_id not in self.user_sessions:
                self.user_sessions[user_id] = set()
            self.user_sessions[user_id].add(session_id)
            
            logger.info(f"Created container {container_id} for session {session_id} (user {user_id})")
            return container_id
            
        except Exception as e:
            logger.error(f"Error getting/creating container for session {session_id}: {e}")
            raise e
    
    async def release_session_container(self, session_id: str, user_id: str) -> bool:
        """Release a session container."""
        try:
            if session_id in self.session_containers:
                container_id = self.session_containers[session_id]
                del self.session_containers[session_id]
                
                # Remove from user sessions
                if user_id in self.user_sessions:
                    self.user_sessions[user_id].discard(session_id)
                    if not self.user_sessions[user_id]:
                        del self.user_sessions[user_id]
                
                logger.info(f"Released container {container_id} for session {session_id}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error releasing container for session {session_id}: {e}")
            return False
    
    async def get_user_sessions(self, user_id: str) -> Set[str]:
        """Get all sessions for a user."""
        return self.user_sessions.get(user_id, set()).copy()
    
    async def get_resource_stats(self) -> Dict[str, Any]:
        """Get resource usage statistics."""
        try:
            total_sessions = len(self.session_containers)
            total_users = len(self.user_sessions)
            
            return {
                "total_sessions": total_sessions,
                "total_users": total_users,
                "max_containers_per_user": self.max_containers_per_user,
                "max_sessions_per_user": self.max_sessions_per_user,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting resource stats: {e}")
            return {"error": str(e)}
    
    async def cleanup_inactive_sessions(self, inactive_threshold_minutes: int = 30) -> int:
        """Clean up inactive sessions (placeholder implementation)."""
        try:
            # In a real implementation, this would check session activity and clean up
            # For now, just return 0 (no cleanup performed)
            return 0
            
        except Exception as e:
            logger.error(f"Error cleaning up inactive sessions: {e}")
            return 0


# Global instance
session_isolation_manager = SessionIsolationManager()
