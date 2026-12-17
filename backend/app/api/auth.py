from fastapi import APIRouter, Depends, HTTPException, status
from supabase import create_client, Client
from app.core.config import settings
from app.core.auth import create_access_token, verify_supabase_token
from app.db.base import get_db
from app.models.models import User
from app.schemas.schemas import Token
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID
import uuid

router = APIRouter(prefix="/api/auth", tags=["auth"])

supabase: Client = create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)


@router.post("/register", response_model=Token)
async def register(email: str, password: str, full_name: str = None):
    try:
        response = supabase.auth.admin.create_user({
            "email": email,
            "password": password,
            "email_confirm": True,
            "user_metadata": {"full_name": full_name} if full_name else {}
        })
        user = response.user

        # Create local user record
        async for db in get_db():
            db_user = User(
                id=UUID(user.id),
                email=user.email,
                full_name=full_name or user.email.split("@")[0],
            )
            db.add(db_user)
            await db.commit()

        access_token = create_access_token(data={"sub": str(user.id)})
        return Token(access_token=access_token)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Registration failed: {str(e)}"
        )


@router.post("/login", response_model=Token)
async def login(email: str, password: str):
    try:
        response = supabase.auth.sign_in_with_password({
            "email": email,
            "password": password
        })
        user = response.user
        session = response.session

        access_token = create_access_token(data={"sub": str(user.id)})
        return Token(access_token=access_token)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Login failed: {str(e)}"
        )


@router.post("/logout")
async def logout():
    return {"message": "Logged out successfully"}


@router.get("/me")
async def get_current_user_info(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(__import__("app.core.auth", fromlist=["get_current_user"]).get_current_user)
):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "avatar_url": current_user.avatar_url,
    }