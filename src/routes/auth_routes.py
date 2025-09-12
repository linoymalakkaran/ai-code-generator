"""
FastAPI routes for auth using Supabase
"""
import os
from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel
from typing import Optional

from supabase_client import supabase

# Feature flags
ENABLE_AZURE_AUTH = os.getenv("ENABLE_AZURE_AUTH", "true").lower() == "true"
ENABLE_EMAIL_REGISTRATION = os.getenv("ENABLE_EMAIL_REGISTRATION", "true").lower() == "true"

router = APIRouter(prefix="/api/auth", tags=["auth"])

class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str

class LoginRequest(BaseModel):
    email: str
    password: str

class OAuthRequest(BaseModel):
    provider: str

@router.post("/register")
async def register(body: RegisterRequest):
    if not ENABLE_EMAIL_REGISTRATION:
        raise HTTPException(status_code=403, detail="Email registration is disabled")
    
    try:
        result = supabase.auth.sign_up({"email": body.email, "password": body.password, "options": {"data": {"name": body.name}}})
        return {"user": result.user, "session": result.session}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/login")
async def login(body: LoginRequest):
    if not ENABLE_EMAIL_REGISTRATION:
        raise HTTPException(status_code=403, detail="Email login is disabled")
    
    try:
        result = supabase.auth.sign_in_with_password({"email": body.email, "password": body.password})
        return {"access_token": result.session.access_token, "expires_in": result.session.expires_in, "user": result.user}
    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))

@router.post("/oauth")
async def oauth_login(body: OAuthRequest):
    if body.provider.lower() != "azure":
        raise HTTPException(status_code=400, detail="Unsupported provider")
    if not ENABLE_AZURE_AUTH:
        raise HTTPException(status_code=403, detail="Azure auth is disabled")
    # Initiate OAuth flow via Supabase
    data = supabase.auth.sign_in_with_oauth(provider="azure", options={"redirect_to": os.getenv("FRONTEND_URL")})
    return {"url": data.url}

@router.get("/me")
async def get_current_user(authorization: Optional[str] = Header(None)):
    """Get current user info from JWT token"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authorization header missing or invalid")
    
    token = authorization.split(" ")[1]
    try:
        # Verify token with Supabase
        user = supabase.auth.get_user(token)
        return {"user": user.user}
    except Exception as e:
        raise HTTPException(status_code=401, detail="Token validation failed")

@router.post("/logout")
async def logout(authorization: Optional[str] = Header(None)):
    """Logout user (optional endpoint for token invalidation)"""
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
        try:
            # Optional: Invalidate token with Supabase
            supabase.auth.sign_out()
        except:
            pass  # Ignore errors, logout is mainly client-side
    
    return {"message": "Logged out successfully"}
