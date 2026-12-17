"""
Phase 6: Commitment Change Detection API

Endpoints:
GET /api/commitments/changes
GET /api/commitments/{commitment_id}/timeline
"""

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User
from app.schemas.schemas import CommitmentEventResponse
from app.services.change_detection import CommitmentChangeDetector, get_change_detector

router = APIRouter(prefix="/api/commitments", tags=["change-detection"])


@router.get("/changes", response_model=dict)
async def get_all_changes(
    lookback_days: int = 365,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    detector: CommitmentChangeDetector = Depends(get_change_detector),
):
    """Get all commitment changes for the user."""
    changes = await detector.detect_changes(current_user.id, lookback_days)
    return changes


@router.get("/{commitment_id}/timeline", response_model=dict)
async def get_commitment_timeline(
    commitment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    detector: CommitmentChangeDetector = Depends(get_change_detector),
):
    """Get the complete timeline of a commitment including all changes."""
    timeline = await detector.get_commitment_timeline(str(commitment_id))
    return timeline