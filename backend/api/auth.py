from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel
import httpx
from core.config import settings

# 1. Define the User model (so 'User' isn't undefined)
class User(BaseModel):
    email: str
    is_active: bool = True

# 2. Define the OAuth2 scheme (so 'oauth2_scheme' isn't undefined)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token", auto_error=False)

# 3. The main Auth logic
async def get_current_user(token: str = Depends(oauth2_scheme)):
    # If we are in demo mode, just let them in!
    if settings.DEMO_MODE:
        return User(email="demo@example.com")
    
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated"
        )
    
    # Verify Google OAuth2 access token via Google tokeninfo endpoint
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"access_token": token},
            )
        if resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired Google OAuth token",
            )
        info = resp.json()
        email = info.get("email")
        if not email:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token missing email scope",
            )
        return User(email=email)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Failed to verify authentication token",
        )

# Helper for routes that specifically need a demo user
async def get_demo_user():
    return User(email="judge@google-hackathon.com")