"""
Session Manager
Handles session information and state management
"""

import logging
from typing import Dict, Optional, Any
from ..interfaces.container_interfaces import ISessionManager

logger = logging.getLogger(__name__)


class SessionManagerService(ISessionManager):
    """Service for managing session information and state"""
    
    def __init__(self):
        self.active_sessions: Dict[str, Dict[str, Any]] = {}
    
    def create_session(self, session_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new session with configuration"""
        try:
            if session_id in self.active_sessions:
                logger.warning(f"⚠️ Session {session_id} already exists, updating...")
                self.active_sessions[session_id].update(config)
            else:
                self.active_sessions[session_id] = {
                    'session_id': session_id,
                    'created_at': config.get('created_at'),
                    'status': 'created',
                    **config
                }
            
            logger.info(f"✅ Created session {session_id}")
            return {
                'status': 'success',
                'session_id': session_id,
                'session_info': self.active_sessions[session_id]
            }
            
        except Exception as e:
            logger.error(f"❌ Error creating session {session_id}: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session information"""
        return self.active_sessions.get(session_id)
    
    def update_session(self, session_id: str, updates: Dict[str, Any]) -> bool:
        """Update session information"""
        try:
            if session_id not in self.active_sessions:
                logger.warning(f"⚠️ Session {session_id} not found for update")
                return False
            
            self.active_sessions[session_id].update(updates)
            logger.debug(f"📝 Updated session {session_id}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error updating session {session_id}: {e}")
            return False
    
    def delete_session(self, session_id: str) -> bool:
        """Delete a session"""
        try:
            if session_id in self.active_sessions:
                del self.active_sessions[session_id]
                logger.info(f"🗑️ Deleted session {session_id}")
                return True
            else:
                logger.warning(f"⚠️ Session {session_id} not found for deletion")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error deleting session {session_id}: {e}")
            return False
    
    def list_sessions(self) -> Dict[str, Dict[str, Any]]:
        """List all active sessions"""
        return self.active_sessions.copy()
    
    def get_session_count(self) -> int:
        """Get number of active sessions"""
        return len(self.active_sessions)
    
    def get_sessions_by_status(self, status: str) -> Dict[str, Dict[str, Any]]:
        """Get sessions filtered by status"""
        return {
            session_id: session_info 
            for session_id, session_info in self.active_sessions.items()
            if session_info.get('status') == status
        }
    
    def cleanup_expired_sessions(self, max_age_hours: int = 24) -> int:
        """Clean up expired sessions (placeholder for future implementation)"""
        # This would implement session expiration logic
        # For now, just return 0
        return 0
