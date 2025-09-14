"""
Supabase-based Session Manager for persistent sessions with Docker containers and chat history.
Replaces the file-based session manager with database storage.
"""
import json
import uuid
import os
from datetime import datetime
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv
from supabase import create_client, Client
from supabase_client import supabase
from interfaces.session_interfaces import SessionManagerComposite

# Load environment variables
load_dotenv()


class SupabaseSessionManager(SessionManagerComposite):
    """Manages persistent sessions using Supabase database"""
    
    def __init__(self, user_jwt_token: str = None):
        """
        Initialize with optional user JWT token for RLS compliance.
        If no token provided, uses service role (for admin operations).
        """
        if user_jwt_token:
            # Create user-authenticated client for RLS operations
            supabase_url = os.getenv("SUPABASE_URL")
            supabase_anon_key = os.getenv("SUPABASE_ANON_KEY")
            
            print(f"🔍 Environment check - SUPABASE_URL: {'✓' if supabase_url else '✗'}")
            print(f"🔍 Environment check - SUPABASE_ANON_KEY: {'✓' if supabase_anon_key else '✗'}")
            
            if not supabase_url or not supabase_anon_key:
                print(f"❌ Missing environment variables:")
                print(f"   SUPABASE_URL: {supabase_url}")
                print(f"   SUPABASE_ANON_KEY: {supabase_anon_key}")
                raise RuntimeError("Missing Supabase environment variables for user authentication")
            
            self.supabase = create_client(supabase_url, supabase_anon_key)
            # Set the user's JWT token in the Authorization header for RLS
            self.supabase.postgrest.auth(user_jwt_token)
            print(f"🔐 Supabase session manager initialized with user authentication")
        else:
            # Use service role client (for admin operations)
            self.supabase = supabase
            print(f"🔑 Supabase session manager initialized with service role")
    
    def session_exists(self, session_id: str, user_id: str = None) -> bool:
        """Check if a session exists for the user"""
        if not user_id:
            return False
            
        try:
            result = self.supabase.table("sessions").select("id").eq("id", session_id).eq("user_id", user_id).execute()
            return len(result.data) > 0
        except Exception as e:
            print(f"❌ Error checking session existence: {e}")
            return False
    
    def create_session(self, session_id: str, user_id: str, container_data: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """Create a new session with container data"""
        title = kwargs.get("title")
        description = kwargs.get("description")
        
        # Check if session already exists
        if self.session_exists(session_id, user_id):
            print(f"📖 Session {session_id} already exists, updating container data")
            # Update existing session with new container data
            return self.update_container_data(session_id, container_data, user_id)
        
        session_data = {
            "id": session_id,
            "user_id": user_id,
            "title": title or f"Session {session_id[:8]}",
            "description": description,
            "latest_result": container_data,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "is_private": True
        }
        
        try:
            result = self.supabase.table("sessions").insert(session_data).execute()
            if result.data:
                print(f"📝 Created session {session_id} for user {user_id}")
                return result.data[0]
            else:
                raise Exception("No data returned from insert")
        except Exception as e:
            print(f"❌ Error creating session {session_id}: {e}")
            raise e
    
    def load_session(self, session_id: str, user_id: str = None) -> Optional[Dict[str, Any]]:
        """Load existing session data for the user"""
        if not user_id:
            return None
            
        try:
            result = self.supabase.table("sessions").select("*").eq("id", session_id).eq("user_id", user_id).execute()
            
            if not result.data:
                print(f"❌ Session {session_id} not found for user {user_id}")
                return None
            
            session_data = result.data[0]
            
            # Update last accessed time
            self._update_session_timestamp(session_id, user_id)
            
            print(f"📖 Loaded session {session_id} for user {user_id}")
            return session_data
            
        except Exception as e:
            print(f"❌ Error loading session {session_id}: {e}")
            return None
    
    def _update_session_timestamp(self, session_id: str, user_id: str) -> bool:
        """Update the session's updated_at timestamp"""
        try:
            self.supabase.table("sessions").update({
                "updated_at": datetime.now().isoformat()
            }).eq("id", session_id).eq("user_id", user_id).execute()
            return True
        except Exception as e:
            print(f"❌ Error updating session timestamp: {e}")
            return False
    
    def save_session(self, session_id: str, session_data: Dict[str, Any], user_id: str = None) -> bool:
        """Update session data in database"""
        if not user_id:
            return False
            
        try:
            update_data = {
                "title": session_data.get("title"),
                "description": session_data.get("description"),
                "latest_result": session_data.get("latest_result"),
                "preview_url": session_data.get("preview_url"),
                "preview_base64": session_data.get("preview_base64"),
                "updated_at": datetime.now().isoformat()
            }
            
            result = self.supabase.table("sessions").update(update_data).eq("id", session_id).eq("user_id", user_id).execute()
            
            if result.data:
                print(f"💾 Updated session {session_id}")
                return True
            else:
                print(f"❌ No session found to update: {session_id}")
                return False
                
        except Exception as e:
            print(f"❌ Error saving session {session_id}: {e}")
            return False
    
    def add_to_chat_history(self, session_id: str, user_id: str, role: str, content: str, message_type: str = "chat") -> bool:
        """Add a message to the session's chat history"""
        message_data = {
            "id": str(uuid.uuid4()),
            "session_id": session_id,
            "user_id": user_id,
            "message": {
                "role": role,
                "content": content,
                "message_type": message_type,
                "timestamp": datetime.now().isoformat()
            },
            "created_at": datetime.now().isoformat()
        }
        
        try:
            result = self.supabase.table("chats").insert(message_data).execute()
            
            if result.data:
                # Update session timestamp
                self._update_session_timestamp(session_id, user_id)
                print(f"💬 Added message to session {session_id}")
                return True
            else:
                print(f"❌ Failed to add message to session {session_id}")
                return False
                
        except Exception as e:
            print(f"❌ Error adding message to chat history: {e}")
            return False
    
    def get_chat_history(self, session_id: str, user_id: str = None) -> List[Dict[str, Any]]:
        """Get the chat history for a session"""
        if not user_id:
            return []
            
        try:
            result = self.supabase.table("chats").select("*").eq("session_id", session_id).eq("user_id", user_id).order("created_at", desc=False).execute()
            
            if result.data:
                # Extract just the message data and add IDs for frontend use
                messages = []
                for chat_record in result.data:
                    message = chat_record["message"]
                    message["id"] = chat_record["id"]  # Add database ID
                    messages.append(message)
                
                print(f"💬 Retrieved {len(messages)} messages for session {session_id}")
                return messages
            else:
                return []
                
        except Exception as e:
            print(f"❌ Error getting chat history for session {session_id}: {e}")
            return []
    
    def clear_chat_history(self, session_id: str, user_id: str = None) -> bool:
        """Clear chat history for a session"""
        if not user_id:
            return False
            
        try:
            result = self.supabase.table("chats").delete().eq("session_id", session_id).eq("user_id", user_id).execute()
            print(f"🗑️ Cleared chat history for session {session_id}")
            return True
        except Exception as e:
            print(f"❌ Error clearing chat history for session {session_id}: {e}")
            return False

    def update_container_data(self, session_id: str, container_data: Dict[str, Any], user_id: str = None) -> Optional[Dict[str, Any]]:
        """Update container information for a session"""
        if not user_id:
            return None
            
        try:
            # Get current session data
            session = self.load_session(session_id, user_id)
            if not session:
                return None
            
            # Merge container data with existing latest_result
            latest_result = session.get("latest_result", {})
            latest_result.update(container_data)
            
            # Update the session
            success = self.save_session(session_id, {
                **session,
                "latest_result": latest_result
            }, user_id)
            
            if success:
                # Return updated session data
                updated_session = self.load_session(session_id, user_id)
                return updated_session
            return None
            
        except Exception as e:
            print(f"❌ Error updating container data: {e}")
            return None
    
    def get_container_data(self, session_id: str, user_id: str = None) -> Optional[Dict[str, Any]]:
        """Get container data for a session"""
        if not user_id:
            return None
            
        session = self.load_session(session_id, user_id)
        if not session:
            return None
        
        return session.get("latest_result", {})

    def list_sessions(self, user_id: str = None, **kwargs) -> List[Dict[str, Any]]:
        """List all sessions for a user with basic info"""
        if not user_id:
            print("❌ No user_id provided to list_sessions")
            return []
            
        limit = kwargs.get("limit", 50)
        print(f"📋 Listing sessions for user {user_id} (limit: {limit})")
        print(f"📋 User ID type: {type(user_id)}")
        print(f"📋 User ID value: '{user_id}'")
        
        try:
            # Use direct query instead of RPC function to avoid SQL issues
            print("🔍 Using direct query method...")
            sessions_result = self.supabase.table("sessions").select("*").eq("user_id", user_id).order("updated_at", desc=True).limit(limit).execute()
            
            print(f"📊 Sessions result: {sessions_result}")
            print(f"📊 Sessions data: {sessions_result.data}")
            
            sessions = []
            if sessions_result.data:
                for session in sessions_result.data:
                    # Get message count separately (less efficient but works)
                    messages_result = self.supabase.table("chats").select("id", count="exact").eq("session_id", session["id"]).eq("user_id", user_id).execute()
                    message_count = messages_result.count or 0
                    
                    sessions.append({
                        "session_id": session["id"],
                        "title": session.get("title", "Untitled Session"),
                        "description": session.get("description", ""),
                        "created_at": session["created_at"],
                        "updated_at": session["updated_at"],
                        "preview_url": session.get("preview_url"),
                        "preview_base64": session.get("preview_base64"),
                        "message_count": message_count,
                        "container_id": session.get("latest_result", {}).get("sandbox_id", "unknown") if session.get("latest_result") else "unknown"
                    })
            
            print(f"✅ Found {len(sessions)} sessions for user {user_id}")
            return sessions
            
        except Exception as e:
            print(f"❌ Error listing sessions for user {user_id}: {e}")
            return []
    
    def delete_session(self, session_id: str, user_id: str = None) -> bool:
        """Delete a session and all its chat history"""
        if not user_id:
            return False
            
        try:
            # Delete chat history first (due to foreign key constraint)
            self.supabase.table("chats").delete().eq("session_id", session_id).eq("user_id", user_id).execute()
            
            # Delete session
            result = self.supabase.table("sessions").delete().eq("id", session_id).eq("user_id", user_id).execute()
            
            if result.data:
                print(f"🗑️ Deleted session {session_id} for user {user_id}")
                return True
            else:
                print(f"❌ Session {session_id} not found for deletion")
                return False
                
        except Exception as e:
            print(f"❌ Error deleting session {session_id}: {e}")
            return False
    
    def update_session_preview(self, session_id: str, user_id: str, preview_url: str = None, preview_base64: str = None) -> bool:
        """Update session preview image"""
        try:
            update_data = {
                "updated_at": datetime.now().isoformat()
            }
            
            if preview_url:
                update_data["preview_url"] = preview_url
            if preview_base64:
                update_data["preview_base64"] = preview_base64
            
            result = self.supabase.table("sessions").update(update_data).eq("id", session_id).eq("user_id", user_id).execute()
            
            if result.data:
                print(f"🖼️ Updated preview for session {session_id}")
                return True
            else:
                return False
                
        except Exception as e:
            print(f"❌ Error updating session preview: {e}")
            return False

    def get_session_preview(self, session_id: str, user_id: str = None) -> Optional[Dict[str, str]]:
        """Get session preview data"""
        if not user_id:
            return None
            
        try:
            result = self.supabase.table("sessions").select("preview_url, preview_base64").eq("id", session_id).eq("user_id", user_id).execute()
            
            if result.data:
                session = result.data[0]
                return {
                    "preview_url": session.get("preview_url"),
                    "preview_base64": session.get("preview_base64")
                }
            return None
        except Exception as e:
            print(f"❌ Error getting session preview: {e}")
            return None


# Create a helper SQL function for efficient session listing with message counts
# This should be run in Supabase SQL editor:
SESSION_STATS_FUNCTION = """
CREATE OR REPLACE FUNCTION get_user_sessions_with_counts(p_user_id UUID, p_limit INTEGER DEFAULT 50)
RETURNS TABLE (
    session_id UUID,
    title TEXT,
    description TEXT,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    preview_url TEXT,
    preview_base64 TEXT,
    message_count BIGINT,
    container_id TEXT
) 
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT 
        s.id as session_id,
        s.title,
        s.description,
        s.created_at,
        s.updated_at,
        s.preview_url,
        s.preview_base64,
        COALESCE(c.message_count, 0) as message_count,
        COALESCE(s.latest_result->>'sandbox_id', 'unknown') as container_id
    FROM public.sessions s
    LEFT JOIN (
        SELECT session_id, COUNT(*) as message_count
        FROM public.chats
        WHERE user_id = p_user_id
        GROUP BY session_id
    ) c ON s.id = c.session_id
    WHERE s.user_id = p_user_id
    ORDER BY s.updated_at DESC
    LIMIT p_limit;
END;
$$;
"""