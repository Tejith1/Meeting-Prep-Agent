"""
Phase 5: Post-Meeting Processing API

Endpoints:
POST /api/meetings/{meeting_id}/process
GET /api/meetings/{meeting_id}/processing-status
"""

import uuid
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, Meeting, MeetingProcessingJob
from app.schemas.schemas import MeetingProcessRequest, MeetingProcessResponse
from app.services.post_meeting_processor import (
    PostMeetingProcessor, get_post_meeting_processor, ProcessingStatus, get_cached_stages
)

router = APIRouter(prefix="/api/meetings", tags=["post-meeting-processing"])


@router.post("/{meeting_id}/process", response_model=MeetingProcessResponse)
async def process_meeting(
    meeting_id: UUID,
    background_tasks: BackgroundTasks,
    request: Optional[MeetingProcessRequest] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    processor: PostMeetingProcessor = Depends(get_post_meeting_processor),
):
    """Run the full post-meeting processing and task classification pipeline."""
    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    job_id = await processor.start_processing(
        meeting_id, current_user.id, request.job_type if request else "full_pipeline"
    )
    result_data = await processor.run_pipeline(uuid.UUID(job_id))

    return MeetingProcessResponse(
        job_id=uuid.UUID(job_id),
        meeting_id=meeting_id,
        stages=result_data.get("stages", {}),
        overall_status=result_data.get("overall_status", ProcessingStatus.FAILED),
    )


@router.get("/{meeting_id}/processing-status")
async def get_processing_status(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the latest processing status and stage breakdown for a meeting."""
    result = await db.execute(
        select(MeetingProcessingJob)
        .where(and_(
            MeetingProcessingJob.meeting_id == meeting_id,
            MeetingProcessingJob.user_id == current_user.id,
        ))
        .order_by(MeetingProcessingJob.created_at.desc())
    )
    job = result.scalars().first()
    if not job:
        raise HTTPException(status_code=404, detail="No processing job found for this meeting")
    return {
        "id": str(job.id),
        "user_id": str(job.user_id),
        "meeting_id": str(job.meeting_id),
        "job_type": job.job_type,
        "status": job.status,
        "error_message": job.error_message,
        "retry_count": job.retry_count,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "stages": get_cached_stages(str(meeting_id)),
    }
