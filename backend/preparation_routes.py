"""
Phase 4: Preparation API Routes

FastAPI endpoints for automatic meeting briefing generation.
"""

from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends, Query, BackgroundTasks
from pydantic import BaseModel, Field

from backend.preparation_service import (
    PreparationService, PreparationBriefing, BriefingScheduler
)


router = APIRouter(prefix="/preparation", tags=["preparation"])


# Request/Response models
class BriefingRequest(BaseModel):
    meeting_id: Optional[str] = Query(None, description="Specific meeting ID to generate briefing for")
    days: int = Field(7, ge=1, le=30, description="Days to look ahead for meetings")
    pre_meeting_hours: int = Field(24, ge=1, le=168, description="Hours before meeting to generate briefing")
    include_emails: bool = True
    include_commitments: bool = True


class BriefingResponse(BaseModel):
    meeting_id: str
    meeting_title: str
    meeting_date: datetime
    participants: int
    open_commitments: int
    key_facts: int
    action_items: List[str]

    class Config:
        from_attributes = True


# Dependency
def get_preparation_service() -> PreparationService:
    # In production, this would properly wire dependencies
    from backend.preparation_service import PreparationService
    return PreparationService()


def get_scheduler() -> BriefingScheduler:
    from backend.preparation_service import BriefingScheduler
    from backend.commitment_service import InMemoryCommitmentStorage
    service = PreparationService(
        commitment_storage=InMemoryCommitmentStorage()
    )
    return BriefingScheduler(service)


@router.post("/briefing", response_model=BriefingResponse)
async def generate_briefing(
    meeting_id: Optional[str] = Query(None, description="Meeting ID"),
    service: PreparationService = Depends(get_preparation_service)
):
    """Generate a briefing for a specific meeting."""
    if not meeting_id:
        raise HTTPException(status_code=400, detail="meeting_id is required")

    briefing = service.generate_briefing(meeting_id)
    return BriefingResponse(
        meeting_id=briefing.meeting_id,
        meeting_title=briefing.meeting_title,
        meeting_date=briefing.meeting_date,
        participants=len(briefing.participants),
        open_commitments=len(briefing.open_commitments),
        key_facts=len(briefing.key_facts),
        action_items=briefing.action_items
    )


@router.get("/briefings/upcoming", response_model=List[BriefingResponse])
async def get_upcoming_briefings(
    days: int = Query(7, ge=1, le=30, description="Days to look ahead"),
    pre_meeting_hours: int = Query(24, ge=1, le=168),
    service: PreparationService = Depends(get_preparation_service)
):
    """Get briefings for all upcoming meetings."""
    briefings = service.generate_upcoming_briefings(days, pre_meeting_hours)
    return [
        BriefingResponse(
            meeting_id=b.meeting_id,
            meeting_title=b.meeting_title,
            meeting_date=b.meeting_date,
            participants=len(b.participants),
            open_commitments=len(b.open_commitments),
            key_facts=len(b.key_facts),
            action_items=b.action_items
        )
        for b in briefings
    ]


@router.get("/briefings/next", response_model=Optional[BriefingResponse])
async def get_next_meeting_briefing(
    service: PreparationService = Depends(get_preparation_service)
):
    """Get briefing for the next upcoming meeting."""
    briefings = service.generate_upcoming_briefings(days=1, pre_meeting_hours=48)
    if not briefings:
        return None
    briefing = briefings[0]
    return BriefingResponse(
        meeting_id=briefing.meeting_id,
        meeting_title=briefing.meeting_title,
        meeting_date=briefing.meeting_date,
        participants=len(briefing.participants),
        open_commitments=len(briefing.open_commitments),
        key_facts=len(briefing.key_facts),
        action_items=briefing.action_items
    )


@router.get("/scheduled/check", response_model=List[BriefingResponse])
async def run_scheduled_check(
    scheduler: BriefingScheduler = Depends(get_scheduler),
    background_tasks: BackgroundTasks = None
):
    """
    Manual trigger for scheduled briefing generation.
    Normally runs automatically via crontab or scheduler.
    """
    briefings = await scheduler.daily_check()
    return [
        BriefingResponse(
            meeting_id=b.meeting_id,
            meeting_title=b.meeting_title,
            meeting_date=b.meeting_date,
            participants=len(b.participants),
            open_commitments=len(b.open_commitments),
            key_facts=len(b.key_facts),
            action_items=b.action_items
        )
        for b in briefings
    ]


@router.get("/scheduled/weekly", response_model=List[BriefingResponse])
async def run_weekly_digest(
    scheduler: BriefingScheduler = Depends(get_scheduler)
):
    """Generate weekly digest of all upcoming meetings."""
    briefings = await scheduler.weekly_digest()
    return [
        BriefingResponse(
            meeting_id=b.meeting_id,
            meeting_title=b.meeting_title,
            meeting_date=b.meeting_date,
            participants=len(b.participants),
            open_commitments=len(b.open_commitments),
            key_facts=len(b.key_facts),
            action_items=b.action_items
        )
        for b in briefings
    ]


# Full briefing detail endpoint
@router.get("/briefing/{meeting_id}", response_model=dict)
async def get_full_briefing(
    meeting_id: str,
    service: PreparationService = Depends(get_preparation_service)
):
    """
    Get the full detailed briefing for a meeting.
    Includes all context, commitments, and action items.
    """
    briefing = service.generate_briefing(meeting_id)
    return briefing.to_dict()