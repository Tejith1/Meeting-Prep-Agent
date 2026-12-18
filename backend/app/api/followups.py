"""
Phase 5: Follow-up Drafts API

Endpoints:
GET /api/followups
POST /api/followups/generate
GET /api/followups/{draft_id}
PUT /api/followups/{draft_id}
POST /api/followups/{draft_id}/approve
POST /api/followups/{draft_id}/send
"""

import os
import sys
import uuid
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, FollowUpDraft, Meeting
from app.schemas.schemas import FollowUpDraftResponse, FollowUpDraftUpdate
from backend.notification_service import GmailSMTPTransport

router = APIRouter(prefix="/api/followups", tags=["followups"])


@router.get("", response_model=List[FollowUpDraftResponse])
async def list_followups(
    status: str = "draft",
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all follow-up drafts for the current user."""
    stmt = select(FollowUpDraft).where(
        and_(FollowUpDraft.user_id == current_user.id, FollowUpDraft.status == status)
    ).order_by(FollowUpDraft.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/generate", response_model=FollowUpDraftResponse)
async def generate_followup(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate a follow-up email draft for a meeting."""
    # Verify meeting ownership
    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    # Check if draft already exists
    existing = await db.execute(
        select(FollowUpDraft).where(
            and_(FollowUpDraft.meeting_id == meeting_id, FollowUpDraft.status == "draft")
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Follow-up draft already exists for this meeting")

    # Get meeting summary and commitments
    from app.services.post_meeting_processor import PostMeetingProcessor
    processor = PostMeetingProcessor(db)
    followup = await processor._generate_followup_draft(meeting, current_user.id, {}, [])

    if not followup:
        raise HTTPException(status_code=400, detail="Could not generate follow-up draft")

    await db.commit()
    return followup


@router.get("/{draft_id}", response_model=FollowUpDraftResponse)
async def get_followup(
    draft_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific follow-up draft."""
    result = await db.execute(
        select(FollowUpDraft).where(
            and_(FollowUpDraft.id == draft_id, FollowUpDraft.user_id == current_user.id)
        )
    )
    draft = result.scalar_one_or_none()
    if not draft:
        raise HTTPException(status_code=404, detail="Follow-up draft not found")
    return draft


@router.put("/{draft_id}", response_model=FollowUpDraftResponse)
async def update_followup(
    draft_id: UUID,
    update: FollowUpDraftUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a follow-up draft."""
    result = await db.execute(
        select(FollowUpDraft).where(
            and_(FollowUpDraft.id == draft_id, FollowUpDraft.user_id == current_user.id)
        )
    )
    draft = result.scalar_one_or_none()
    if not draft:
        raise HTTPException(status_code=404, detail="Follow-up draft not found")

    if update.subject is not None:
        draft.subject = update.subject
    if update.body is not None:
        draft.body = update.body
    if update.status is not None:
        draft.status = update.status

    draft.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(draft)
    return draft


@router.post("/{draft_id}/approve", response_model=FollowUpDraftResponse)
async def approve_followup(
    draft_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Approve a follow-up draft (ready to send)."""
    result = await db.execute(
        select(FollowUpDraft).where(
            and_(FollowUpDraft.id == draft_id, FollowUpDraft.user_id == current_user.id)
        )
    )
    draft = result.scalar_one_or_none()
    if not draft:
        raise HTTPException(status_code=404, detail="Follow-up draft not found")

    draft.status = "approved"
    draft.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(draft)
    return draft


@router.post("/{draft_id}/send", response_model=FollowUpDraftResponse)
async def send_followup(
    draft_id: UUID,
    recipient_email: Optional[str] = Query(None, description="Recipient email (optional, uses contact email if not provided)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Send a follow-up email to participants."""
    result = await db.execute(
        select(FollowUpDraft).where(
            and_(FollowUpDraft.id == draft_id, FollowUpDraft.user_id == current_user.id)
        )
    )
    draft = result.scalar_one_or_none()
    if not draft:
        raise HTTPException(status_code=404, detail="Follow-up draft not found")

    if draft.status != "approved":
        raise HTTPException(status_code=400, detail="Draft must be approved before sending")

    # Get meeting details for email context
    meeting_result = await db.execute(
        select(Meeting).where(Meeting.id == draft.meeting_id)
    )
    meeting = meeting_result.scalar_one_or_none()

    if not meeting:
        raise HTTPException(status_code=400, detail="Meeting not found")

    # Build email content
    subject = draft.subject or f"Follow-up: {meeting.title}"
    body = draft.body or f"Hi,\n\nFollowing up on our meeting '{meeting.title}'.\n\n"

    # Send email
    transport = GmailSMTPTransport()
    success = transport.send_email(recipient_email or draft.meeting_id, subject, body)

    if not success:
        raise HTTPException(status_code=500, detail="Failed to send email. Check server configuration.")

    # Update draft status
    draft.status = "sent"
    draft.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(draft)
    return draft