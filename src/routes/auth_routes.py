"""
Authentication routes for token management and refresh.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Dict, Any, Optional
import os
from supabase_client import supabase
from utils.token_refresh import token_refresh_manager

router = APIRouter(prefix="/api/auth", tags=["authentication"])
security = HTTPBearer()

class LoginRequest(BaseModel):
    email: str
    password: str

class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str

class OAuthRequest(BaseModel):
    provider: str = "azure"

@router.get("/me")
async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, Any]:
    """Get current user information from JWT token."""
    try:
        token = credentials.credentials
        token_info = token_refresh_manager.get_token_info(token)
        
        if not token_info or token_info.get("is_expired", True):
            raise HTTPException(status_code=401, detail="Token is expired or invalid")
        
        return {
            "success": True,
            "user": {
                "id": token_info.get("user_id"),
                "email": token_info.get("email"),
                "role": token_info.get("role")
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Error getting user info: {str(e)}")

@router.post("/login")
async def login(request: LoginRequest) -> Dict[str, Any]:
    """Login with email and password."""
    try:
        response = supabase.auth.sign_in_with_password({
            "email": request.email,
            "password": request.password
        })
        
        if response.session:
            return {
                "success": True,
                "user": {
                    "id": response.session.user.id,
                    "email": response.session.user.email
                },
                "access_token": response.session.access_token,
                "refresh_token": response.session.refresh_token,
                "expires_at": response.session.expires_at
            }
        else:
            raise HTTPException(status_code=401, detail="Login failed")
            
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Login failed: {str(e)}")

@router.post("/register")
async def register(request: RegisterRequest) -> Dict[str, Any]:
    """Register a new user."""
    try:
        response = supabase.auth.sign_up({
            "email": request.email,
            "password": request.password,
            "options": {
                "data": {
                    "name": request.name
                }
            }
        })
        
        if response.user:
            return {
                "success": True,
                "user": {
                    "id": response.user.id,
                    "email": response.user.email
                },
                "message": "Registration successful. Please check your email to verify your account."
            }
        else:
            raise HTTPException(status_code=400, detail="Registration failed")
            
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Registration failed: {str(e)}")

@router.post("/oauth")
async def oauth_login(request: OAuthRequest) -> Dict[str, Any]:
    """Initiate OAuth login."""
    try:
        response = supabase.auth.sign_in_with_oauth({
            "provider": request.provider,
            "options": {
                "redirect_to": f"{os.getenv('FRONTEND_URL', 'http://localhost:5173')}/auth/callback"
            }
        })
        
        if response.url:
            return {
                "success": True,
                "url": response.url
            }
        else:
            raise HTTPException(status_code=400, detail="OAuth login failed")
            
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"OAuth login failed: {str(e)}")

@router.get("/callback")
async def oauth_callback(request: Request) -> Dict[str, Any]:
    """Handle OAuth callback from Azure."""
    try:
        # Get the authorization code from the query parameters
        code = request.query_params.get("code")
        state = request.query_params.get("state")
        
        if not code:
            raise HTTPException(status_code=400, detail="Missing authorization code")
        
        # Exchange the code for a session
        response = supabase.auth.exchange_code_for_session({
            "auth_code": code
        })
        
        if response.session:
            return {
                "success": True,
                "user": {
                    "id": response.session.user.id,
                    "email": response.session.user.email,
                    "name": response.session.user.user_metadata.get("name", ""),
                    "avatar_url": response.session.user.user_metadata.get("avatar_url", "")
                },
                "access_token": response.session.access_token,
                "refresh_token": response.session.refresh_token,
                "expires_at": response.session.expires_at
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to exchange code for session")
            
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"OAuth callback failed: {str(e)}")

@router.get("/token-info")
async def get_token_info(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, Any]:
    """Get information about the current JWT token."""
    try:
        token = credentials.credentials
        token_info = token_refresh_manager.get_token_info(token)
        
        return {
            "success": True,
            "token_info": token_info
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error getting token info: {str(e)}")

@router.post("/refresh-token")
async def refresh_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, Any]:
    """Refresh the JWT token using Supabase."""
    try:
        current_token = credentials.credentials
        
        # Check if token is expired
        if token_refresh_manager.is_token_expired(current_token):
            raise HTTPException(status_code=401, detail="Token is expired. Please log in again.")
        
        # Use Supabase to refresh the token
        response = supabase.auth.refresh_session(current_token)
        
        if response.session:
            return {
                "success": True,
                "access_token": response.session.access_token,
                "refresh_token": response.session.refresh_token,
                "expires_at": response.session.expires_at,
                "user": {
                    "id": response.session.user.id,
                    "email": response.session.user.email
                }
            }
        else:
            raise HTTPException(status_code=401, detail="Failed to refresh token")
            
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Token refresh failed: {str(e)}")

@router.post("/logout")
async def logout(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> Dict[str, Any]:
    """Logout the user and invalidate the session."""
    try:
        if credentials:
            token = credentials.credentials
            # Use Supabase to sign out
            supabase.auth.sign_out(token)
        
        return {
            "success": True,
            "message": "Successfully logged out"
        }
    except Exception as e:
        # Even if logout fails, we should return success
        return {
            "success": True,
            "message": "Logged out (session may still be active on server)"
        }

@router.get("/check-token")
async def check_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, Any]:
    """Check if the current token is valid and not expired."""
    try:
        token = credentials.credentials
        token_info = token_refresh_manager.get_token_info(token)
        
        return {
            "success": True,
            "valid": not token_info.get("is_expired", True),
            "expiring_soon": token_info.get("is_expiring_soon", False),
            "should_refresh": token_info.get("should_refresh", False),
            "expires_at": token_info.get("expires_at_local"),
            "time_until_expiry": str(token_info.get("time_until_expiry", "Unknown"))
        }
    except Exception as e:
        return {
            "success": False,
            "valid": False,
            "error": str(e)
        }