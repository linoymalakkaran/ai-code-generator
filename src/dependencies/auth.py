from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from supabase_client import supabase

security = HTTPBearer()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials
    # Verify token via Supabase Auth
    user_response = supabase.auth.get_user(token)
    if hasattr(user_response, 'error') and user_response.error:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user = getattr(user_response, 'user', None) or user_response
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user
