import asyncio
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from supabase import Client, ClientOptions, create_client

from app.core.auth import create_access_token, get_current_user
from app.core.config import settings
from app.db.base import get_db
from app.models.models import User
from app.schemas.schemas import Token


class VerifyTokenRequest(BaseModel):
    token: str


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


router = APIRouter(prefix="/api/auth", tags=["auth"])


def _create_admin_client() -> Client:
    return create_client(
        settings.SUPABASE_URL,
        settings.SUPABASE_SERVICE_ROLE_KEY,
        options=ClientOptions(auto_refresh_token=False, persist_session=False),
    )


def _create_auth_client() -> Client:
    return create_client(
        settings.SUPABASE_URL,
        settings.SUPABASE_ANON_KEY,
        options=ClientOptions(auto_refresh_token=False, persist_session=False),
    )


async def _ensure_local_user(
    db: AsyncSession,
    user_id: UUID,
    email: str,
    full_name: Optional[str] = None,
) -> User:
    existing = await db.execute(select(User).where(User.id == user_id))
    db_user = existing.scalar_one_or_none()
    if db_user is None:
        db_user = User(
            id=user_id,
            email=email,
            full_name=full_name or email.split("@")[0],
        )
        db.add(db_user)
        await db.commit()
    return db_user


@router.post("/register", response_model=Token)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    try:
        admin_client = _create_admin_client()
        response = await asyncio.to_thread(
            admin_client.auth.admin.create_user,
            {
                "email": payload.email,
                "password": payload.password,
                "email_confirm": True,
                "user_metadata": {"full_name": payload.full_name} if payload.full_name else {},
            },
        )
        user = response.user
        await _ensure_local_user(db, UUID(user.id), user.email, payload.full_name)

        access_token = create_access_token(data={"sub": str(user.id)})
        return Token(access_token=access_token)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Registration failed: {str(e)}",
        )


@router.post("/login", response_model=Token)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    try:
        auth_client = _create_auth_client()
        response = await asyncio.to_thread(
            auth_client.auth.sign_in_with_password,
            {
                "email": payload.email,
                "password": payload.password,
            },
        )
        user = response.user
        meta_name = (user.user_metadata or {}).get("full_name") if hasattr(user, "user_metadata") else None
        await _ensure_local_user(db, UUID(user.id), user.email, meta_name)

        access_token = create_access_token(data={"sub": str(user.id)})
        return Token(access_token=access_token)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Login failed: {str(e)}",
        )


@router.post("/logout")
async def logout():
    return {"message": "Logged out successfully"}


@router.post("/verify-token")
async def verify_token(payload: VerifyTokenRequest):
    """Verify a Supabase access token and return user info"""
    try:
        auth_client = _create_auth_client()
        user = await asyncio.to_thread(auth_client.auth.get_user, payload.token)
        if user is None or not user.user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        return {"id": str(user.user.id), "email": user.user.email, "access_token": payload.token}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Token verification failed: {str(e)}")


@router.get("/me")
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "avatar_url": current_user.avatar_url,
    }
