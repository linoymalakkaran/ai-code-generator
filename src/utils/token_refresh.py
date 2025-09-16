"""
Token refresh utilities for handling JWT token expiration and refresh.
"""
import jwt
import time
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import os

class TokenRefreshManager:
    """Manages JWT token refresh and expiration checking."""
    
    def __init__(self):
        self.supabase_jwt_secret = os.getenv("SUPABASE_JWT_SECRET")
        self.refresh_threshold_minutes = 5  # Refresh token 5 minutes before expiry
    
    def is_token_expired(self, token: str) -> bool:
        """Check if a JWT token is expired."""
        try:
            # Decode without verification to check expiry
            payload = jwt.decode(token, options={"verify_signature": False, "verify_exp": False})
            exp_timestamp = payload.get("exp", 0)
            current_timestamp = time.time()
            return current_timestamp >= exp_timestamp
        except Exception as e:
            print(f"❌ Error checking token expiry: {e}")
            return True
    
    def is_token_expiring_soon(self, token: str) -> bool:
        """Check if a JWT token will expire within the refresh threshold."""
        try:
            # Decode without verification to check expiry
            payload = jwt.decode(token, options={"verify_signature": False, "verify_exp": False})
            exp_timestamp = payload.get("exp", 0)
            current_timestamp = time.time()
            time_until_expiry = exp_timestamp - current_timestamp
            threshold_seconds = self.refresh_threshold_minutes * 60
            return time_until_expiry <= threshold_seconds
        except Exception as e:
            print(f"❌ Error checking token expiry: {e}")
            return True
    
    def get_token_expiry_time(self, token: str) -> Optional[datetime]:
        """Get the expiry time of a JWT token."""
        try:
            payload = jwt.decode(token, options={"verify_signature": False, "verify_exp": False})
            exp_timestamp = payload.get("exp", 0)
            if exp_timestamp:
                # Convert Unix timestamp to datetime (UTC)
                return datetime.utcfromtimestamp(exp_timestamp)
        except Exception as e:
            print(f"❌ Error getting token expiry time: {e}")
        return None
    
    def get_time_until_expiry(self, token: str) -> Optional[timedelta]:
        """Get the time remaining until token expiry."""
        try:
            expiry_time = self.get_token_expiry_time(token)
            if expiry_time:
                return expiry_time - datetime.utcnow()
        except Exception as e:
            print(f"❌ Error calculating time until expiry: {e}")
        return None
    
    def format_expiry_time(self, token: str) -> str:
        """Format token expiry time for display."""
        expiry_time = self.get_token_expiry_time(token)
        if expiry_time:
            # Convert to local time (GMT+4)
            local_time = expiry_time + timedelta(hours=4)
            return local_time.strftime("%Y-%m-%d %H:%M:%S")
        return "Unknown"
    
    def should_refresh_token(self, token: str) -> bool:
        """Determine if a token should be refreshed."""
        return self.is_token_expiring_soon(token) and not self.is_token_expired(token)
    
    def get_token_info(self, token: str) -> Dict[str, Any]:
        """Get comprehensive token information."""
        try:
            payload = jwt.decode(token, options={"verify_signature": False, "verify_exp": False})
            expiry_time = self.get_token_expiry_time(token)
            time_until_expiry = self.get_time_until_expiry(token)
            
            return {
                "user_id": payload.get("sub"),
                "email": payload.get("email"),
                "role": payload.get("role"),
                "issued_at": datetime.utcfromtimestamp(payload.get("iat", 0)) if payload.get("iat") else None,
                "expires_at": expiry_time,
                "expires_at_local": (expiry_time + timedelta(hours=4)) if expiry_time else None,
                "time_until_expiry": time_until_expiry,
                "is_expired": self.is_token_expired(token),
                "is_expiring_soon": self.is_token_expiring_soon(token),
                "should_refresh": self.should_refresh_token(token)
            }
        except Exception as e:
            print(f"❌ Error getting token info: {e}")
            return {
                "is_expired": True,
                "is_expiring_soon": True,
                "should_refresh": False,
                "error": str(e)
            }

# Create singleton instance
token_refresh_manager = TokenRefreshManager()
