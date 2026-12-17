"""
Phase 6: Personalization API

Endpoints:
POST /api/preferences
GET /api/preferences
GET /api/preferences/{preference_id}
PUT /api/preferences/{preference_id}
DELETE /api/preferences/{preference_id}
GET /api/preferences/suggestions
"""

from typing import List, Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, UserMeetingPreference
from app.schemas.schemas import (
    PreferenceResponse, PreferenceCreate, PreferenceUpdate
)
from app.services.personalization import PersonalizationEngine, get_personalization_engine

router = APIRouter(prefix="/api/preferences", tags=["personalization"])


@router.post("", response_model=PreferenceResponse)
async def create_preference(
    preference: PreferenceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    engine: PersonalizationEngine = Depends(get_personalization_engine),
):
    """Create or update a user meeting preference."""
    pref = await engine.set_preference(
        user_id=current_user.id,
        preference_key=preference.preference_key,
        preference_value=preference.preference_value,
        source=preference.source,
        confidence=preference.confidence,
        user_verified=preference.user_verified,
    )
    await db.commit()
    await db.refresh(pref)
    return pref


@router.get("", response_model=List[PreferenceResponse])
async def list_preferences(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all preferences for the current user."""
    result = await db.execute(
        select(UserMeetingPreference).where(UserMeetingPreference.user_id == current_user.id)
    )
    return result.scalars().all()


@router.get("/{preference_id}", response_model=PreferenceResponse)
async def get_preference(
    preference_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific preference."""
    result = await db.execute(
        select(UserMeetingPreference).where(
            and_(
                UserMeetingPreference.id == preference_id,
                UserMeetingPreference.user_id == current_user.id,
            )
        )
    )
    pref = result.scalar_one_or_none()
    if not pref:
        raise HTTPException(status_code=404, detail="Preference not found")
    return pref


@router.put("/{preference_id}", response_model=PreferenceResponse)
async def update_preference(
    preference_id: UUID,
    update: PreferenceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a preference."""
    result = await db.execute(
        select(UserMeetingPreference).where(
            and_(
                UserMeetingPreference.id == preference_id,
                UserMeetingPreference.user_id == current_user.id,
            )
        )
    )
    pref = result.scalar_one_or_none()
    if not pref:
        raise HTTPException(status_code=404, detail="Preference not found")

    if update.preference_value is not None:
        pref.preference_value = update.preference_value
    if update.source is not None:
        pref.source = update.source
    if update.confidence is not None:
        pref.confidence = update.confidence
    if update.user_verified is not None:
        pref.user_verified = update.user_verified

    pref.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(pref)
    return pref


@router.delete("/{preference_id}", status_code=204)
async def delete_preference(
    preference_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a preference."""
    result = await db.execute(
        select(UserMeetingPreference).where(
            and_(
                UserMeetingPreference.id == preference_id,
                UserMeetingPreference.user_id == current_user.id,
            )
        )
    )
    pref = result.scalar_one_or_none()
    if not pref:
        raise HTTPException(status_code=404, detail="Preference not found")

    await db.delete(pref)
    await db.commit()


@router.get("/suggestions", response_model=dict)
async def get_suggestions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    engine: PersonalizationEngine = Depends(get_personalization_engine),
):
    """Get AI-suggested preferences based on meeting history."""
    suggestions = await engine.suggest_preferences(current_user.id)
    return {"suggestions": suggestions}