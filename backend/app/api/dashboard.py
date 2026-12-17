from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, Contact, Meeting, MeetingSummary, MeetingStatus
from app.schemas.schemas import DashboardStats, MeetingResponse, MeetingSummaryResponse

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStats)
async def get_dashboard_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Total contacts
    contact_count = await db.execute(
        select(func.count(Contact.id)).where(Contact.user_id == current_user.id)
    )
    total_contacts = contact_count.scalar()

    # Total meetings
    meeting_count = await db.execute(
        select(func.count(Meeting.id)).where(Meeting.user_id == current_user.id)
    )
    total_meetings = meeting_count.scalar()

    # Recent meetings
    recent_meetings_result = await db.execute(
        select(Meeting)
        .where(Meeting.user_id == current_user.id)
        .order_by(desc(Meeting.meeting_date))
        .limit(10)
    )
    recent_meetings = recent_meetings_result.scalars().all()

    # Recent summaries
    recent_summaries_result = await db.execute(
        select(MeetingSummary)
        .where(MeetingSummary.user_id == current_user.id)
        .order_by(desc(MeetingSummary.created_at))
        .limit(10)
    )
    recent_summaries = recent_summaries_result.scalars().all()

    return DashboardStats(
        total_contacts=total_contacts,
        total_meetings=total_meetings,
        recent_meetings=recent_meetings,
        recent_summaries=recent_summaries,
    )