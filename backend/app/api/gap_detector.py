"""
Phase 6: Meeting Gap Detector API

Endpoints:
GET /api/contacts/{contact_id}/gaps
"""

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, Contact
from app.schemas.schemas import MeetingGapResponse
from app.services.gap_detector import MeetingGapDetector, get_gap_detector

router = APIRouter(prefix="/api/contacts", tags=["gap-detector"])


@router.get("/{contact_id}/gaps", response_model=MeetingGapResponse)
async def detect_meeting_gaps(
    contact_id: UUID,
    upcoming_meeting_id: UUID = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    gap_detector: MeetingGapDetector = Depends(get_gap_detector),
):
    """
    Detect potential gaps for an upcoming meeting with a contact.
    """
    # Verify contact ownership
    result = await db.execute(
        select(Contact).where(
            and_(Contact.id == contact_id, Contact.user_id == current_user.id)
        )
    )
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    gaps = await gap_detector.detect_gaps(
        contact_id=contact_id,
        user_id=current_user.id,
        upcoming_meeting_id=upcoming_meeting_id,
    )

    # Get contact name
    contact_name = contact.full_name

    return MeetingGapResponse(
        contact_id=contact_id,
        contact_name=contact_name,
        alerts=gaps.get("alerts", []),
    )