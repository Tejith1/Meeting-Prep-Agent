"""
Phase 5: Decisions API

Endpoints:
GET /api/meetings/{meeting_id}/decisions
POST /api/meetings/{meeting_id}/decisions/{decision_id}/review
"""

from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, Meeting, Decision
from app.schemas.schemas import DecisionResponse, DecisionReview

router = APIRouter(prefix="/api/meetings", tags=["decisions"])


@router.get("/{meeting_id}/decisions", response_model=List[DecisionResponse])
async def get_meeting_decisions(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all decisions for a meeting."""
    # Verify meeting ownership
    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Meeting not found")

    result = await db.execute(
        select(Decision).where(Decision.meeting_id == meeting_id)
    )
    return result.scalars().all()


@router.post("/decisions/{decision_id}/review", response_model=DecisionResponse)
async def review_decision(
    decision_id: UUID,
    review: DecisionReview,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Approve, edit, or reject a decision (human-in-the-loop)."""
    result = await db.execute(
        select(Decision).join(Decision.meeting).where(
            and_(Decision.id == decision_id, Decision.meeting.has(user_id=current_user.id))
        )
    )
    decision = result.scalar_one_or_none()
    if not decision:
        raise HTTPException(status_code=404, detail="Decision not found")

    decision.review_status = review.review_status
    if review.description is not None:
        decision.description = review.description

    await db.commit()
    await db.refresh(decision)
    return decision