"""
WebSocket authentication utilities for validating JWT tokens and extracting user information.
"""
import jwt
import os
from typing import Optional, Dict, Any
from fastapi import WebSocket

# Import Supabase client for token validation
try:
    from supabase_client import supabase
    SUPABASE_AVAILABLE = True
except ImportError:
    SUPABASE_AVAILABLE = False
    print("Warning: Supabase client not available for websocket authentication")


class WebSocketAuthError(Exception):
    """Exception raised when websocket authentication fails."""
    pass


class WebSocketAuth:
    """Utility class for handling websocket authentication."""
    
    def __init__(self):
        self.jwt_secret = os.getenv("JWT_SECRET_KEY")
        self.supabase_jwt_secret = os.getenv("SUPABASE_JWT_SECRET")
    
    def extract_user_from_websocket(self, websocket: WebSocket, return_token: bool = False) -> Optional[Dict[str, Any]]:
        """
        Extract and validate user information from websocket connection.
        
        Args:
            websocket: The WebSocket connection
            return_token: If True, returns tuple of (user_info, token), otherwise just user_info
        
        Returns:
            Dict with user info including 'id' field, or None if authentication fails
            If return_token=True, returns tuple of (user_info, token) or None
        """
        try:
            token = None
            
            # Method 1: Check for Authorization header with Bearer token
            auth_header = websocket.headers.get("authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header.split(" ")[1]
                user_info = self._validate_jwt_token(token)
                if user_info:
                    print(f"🔐 Authenticated user via Bearer token: {user_info.get('id', 'unknown')}")
                    return (user_info, token) if return_token else user_info
            
            # Method 2: Check for token in query parameters
            query_params = websocket.query_params
            if "token" in query_params:
                token = query_params["token"]
                user_info = self._validate_jwt_token(token)
                if user_info:
                    print(f"🔐 Authenticated user via query token: {user_info.get('id', 'unknown')}")
                    return (user_info, token) if return_token else user_info
            
            # Method 3: Check for direct user_id in query params (for testing purposes)
            if "user_id" in query_params:
                user_id = query_params["user_id"]
                if self._is_valid_uuid(user_id):
                    print(f"🔐 Using direct user_id from query (test mode): {user_id}")
                    test_user_info = {"id": user_id, "email": f"user-{user_id[:8]}@example.com"}
                    return (test_user_info, None) if return_token else test_user_info
            
            print("❌ No valid authentication found in websocket connection")
            return None
            
        except Exception as e:
            print(f"❌ Error extracting user from websocket: {e}")
            return None
    
    def _validate_jwt_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Validate JWT token and extract user information."""
        try:
            # First try using Supabase client for validation (recommended)
            if SUPABASE_AVAILABLE:
                try:
                    user_response = supabase.auth.get_user(token)
                    if user_response and user_response.user:
                        user = user_response.user
                        print(f"✅ Valid Supabase token for user: {user.id}")
                        return {
                            "id": user.id,
                            "email": user.email,
                            "role": "authenticated"
                        }
                except Exception as supabase_error:
                    print(f"❌ Supabase token validation failed: {supabase_error}")
            
            # Fallback: Try manual JWT decoding with Supabase JWT secret
            try:
                payload = jwt.decode(token, self.supabase_jwt_secret, algorithms=["HS256"])
                user_id = payload.get("sub")
                if user_id and self._is_valid_uuid(user_id):
                    print(f"✅ Valid JWT token (manual decode) for user: {user_id}")
                    return {
                        "id": user_id,
                        "email": payload.get("email"),
                        "role": payload.get("role", "authenticated")
                    }
            except jwt.ExpiredSignatureError:
                print(f"❌ JWT token expired - rejecting connection")
                # Don't allow expired tokens - user must refresh
                return None
            except jwt.InvalidTokenError as e:
                print(f"❌ Supabase JWT manual decode failed: {e}")
            
            # Try custom JWT secret as final fallback
            try:
                payload = jwt.decode(token, self.jwt_secret, algorithms=["HS256"])
                user_id = payload.get("user_id") or payload.get("sub")
                if user_id and self._is_valid_uuid(user_id):
                    print(f"✅ Valid custom JWT token for user: {user_id}")
                    return {
                        "id": user_id,
                        "email": payload.get("email"),
                        "role": payload.get("role", "user")
                    }
            except jwt.ExpiredSignatureError:
                print(f"❌ Custom JWT token expired - rejecting connection")
                # Don't allow expired tokens - user must refresh
                return None
            except jwt.InvalidTokenError as e:
                print(f"❌ Custom JWT decode failed: {e}")
            
            print(f"❌ All JWT token validation methods failed")
            return None
            
        except Exception as e:
            print(f"❌ Error validating JWT token: {e}")
            return None
    
    def _is_valid_uuid(self, uuid_string: str) -> bool:
        """Check if string is a valid UUID format."""
        try:
            import uuid
            uuid.UUID(uuid_string)
            return True
        except (ValueError, TypeError):
            return False


# Create singleton instance
websocket_auth = WebSocketAuth()