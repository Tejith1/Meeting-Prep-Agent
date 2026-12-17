"""
Phase 4: Automatic Meeting Preparation API

Endpoints for generating pre-meeting briefings.
Integrates with existing commitments, calendar (to be added), and memory systems.
"""

from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, Meeting, MeetingSummary, Commitment
from app.schemas.schemas import (
    PreparationBriefing,
    MeetingSummaryResponse
)
from app.services.memory_service import MemoryService
from app.services.retrieval_service import RetrievalService
from app.services.relationship_intelligence import RelationshipIntelligence as RelationshipIntelligenceService
from app.services.personalization import PersonalizationEngine


router = APIRouter(prefix="/api/preparation", tags=["preparation"])


@router.get("/briefings/upcoming", response_model=List[PreparationBriefing])
async def get_upcoming_briefings(
    days: int = Query(7, ge=1, le=30),
    pre_meeting_hours: int = Query(24, ge=1, le=168),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get briefings for all upcoming meetings.

    This will integrate with Google Calendar in Phase 4.
    Currently returns placeholder data for meetings stored in the system.
    """
    # TODO: Integrate with Google Calendar API
    # meetings = await calendar_service.get_upcoming_meetings(days, pre_meeting_hours)

    now = datetime.utcnow()
    target_time = now + timedelta(hours=pre_meeting_hours)

    # Get upcoming meetings from Phase 1 system
    results = await db.execute(
        select(Meeting).where(
            and_(
                Meeting.user_id == current_user.id,
                Meeting.meeting_date >= now,
                Meeting.meeting_date <= target_time
            )
        ).order_by(Meeting.meeting_date.asc()).limit(days * 5)
    )
    meetings = results.scalars().all()

    briefings = []
    for meeting in meetings:
        briefing = await generate_briefing_for_meeting(
            meeting, current_user, db
        )
        briefings.append(briefing)

    return briefings


async def generate_briefing_for_meeting(
    meeting: Meeting,
    current_user: User,
    db: AsyncSession
) -> PreparationBriefing:
    """Generate a complete briefing for a meeting."""

    # Get participants
    from app.services.meeting_processor import MeetingProcessor
    processor = MeetingProcessor(db, current_user)

    participants = await processor.get_meeting_participants(meeting.id)

    # Get meeting summary
    summary_service = MemoryService(db, current_user)
    meeting_summary = await summary_service.get_meeting_summary(meeting.id)

    # Get open commitments for participants
    results = await db.execute(
        select(Commitment).where(
            and_(
                Commitment.user_id == current_user.id,
                Commitment.status == "active",
                Commitment.meeting_id.in_(
                    select(Meeting.id).where(Meeting.user_id == current_user.id)
                ) if False else True  # Placeholder condition
            )
        )
    )
    # Get commitments related to meeting participants
    participant_ids = [p.id for p in participants if p.id]
    if participant_ids:
        stmt = select(Commitment).where(
            and_(
                Commitment.user_id == current_user.id,
                Commitment.status == "active",
                Commitment.contact_id.in_(participant_ids)
            )
        )
        results = await db.execute(stmt)
    open_commitments = results.scalars().all()

    # Get recent context
    retrieval = RetrievalService(db, current_user)
    recent_context = []
    for p in participants:
        if p.id:
            context = await retrieval.get_interaction_context(str(p.id), days=30)
            recent_context.extend(context)

    # Get relationship insights
    rel_int = RelationshipIntelligenceService(db)
    insights = []
    for p in participants:
        if p.id:
            p_insights = await rel_int.get_contact_insights(str(p.id))
            insights.extend(p_insights.get("insights", []))

    # Apply user preferences
    prefs = PersonalizationEngine()

    # Convert participants to response format
    from app.schemas.schemas import ContactResponse
    participant_list = []
    for p in participants:
        if hasattr(p, '__dict__'):
            p_dict = {k: v for k, v in p.__dict__.items() if not k.startswith('_')}
            participant_list.append(ContactResponse(**p_dict) if p_dict else p)

    # Build briefing data
    briefing_data = {
        "meeting_id": meeting.id,
        "meeting_title": meeting.title,
        "meeting_date": meeting.meeting_date,
        "participants": participant_list,
        "meeting_summary": meeting_summary,
        "open_commitments": open_commitments,
        "recent_context": recent_context[:10],
        "relationship_insights": insights,
    }

    return await prefs.apply_preferences_to_briefing(briefing_data)


@router.get("/briefings/next", response_model=Optional[PreparationBriefing])
async def get_next_meeting_briefing(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get briefing for the next upcoming meeting."""
    briefings = await get_upcoming_briefings(days=1, pre_meeting_hours=48)
    if not briefings:
        return None
    return briefings[0]


@router.post("/trigger", response_model=dict)
async def trigger_briefing_generation(
    meeting_id: Optional[UUID] = Query(None, description="Specific meeting ID (optional)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Manually trigger briefing generation.
    Useful for testing or manual generation before important meetings.
    """
    if meeting_id:
        meeting = await db.get(Meeting, meeting_id)
        if not meeting or meeting.user_id != current_user.id:
            raise HTTPException(status_code=404, detail="Meeting not found")
        briefing = await generate_briefing_for_meeting(meeting, current_user, db)
        return {"briefing": briefing.model_dump() if briefing else None}
    else:
        briefings = await get_upcoming_briefings(days=1)
        return {
            "generated_briefings": len(briefings),
            "next_meeting": briefings[0].meeting_title if briefings else None
        }


@router.get("/check", response_model=dict)
async def manual_check(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Manual trigger for checking upcoming meetings.
    Normally runs automatically via scheduler.
    """
    briefings = await get_upcoming_briefings(days=1, pre_meeting_hours=48)
    return {
        "checked_at": datetime.utcnow().isoformat(),
        "meetings_needing_preparation": len(briefings),
        "details": [
            {
                "meeting": b.meeting_title,
                "date": b.meeting_date.isoformat(),
                "participants": len(b.participants),
                "open_commitments": len(b.open_commitments)
            }
            for b in briefings[:5]  # First 5
        ] if briefings else []
    }