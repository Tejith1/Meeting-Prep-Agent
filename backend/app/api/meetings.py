from typing import List, Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import selectinload

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import Meeting, Contact, User, MeetingParticipant, Transcript, MeetingSummary, TranscriptStatus, MeetingStatus
from app.schemas.schemas import MeetingCreate, MeetingUpdate, MeetingResponse, MeetingDetailResponse, ContactResponse, TranscriptResponse, TranscriptTextResponse, MeetingSummaryResponse
from app.services.transcript_processor import transcript_processor
from app.services.gemini_service import gemini_service
from app.services.memory_service import MemoryService

router = APIRouter(prefix="/api/meetings", tags=["meetings"])


@router.get("", response_model=List[MeetingResponse])
async def list_meetings(
    search: Optional[str] = Query(None),
    status: Optional[MeetingStatus] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    stmt = select(Meeting).where(Meeting.user_id == current_user.id).options(selectinload(Meeting.participants).selectinload(MeetingParticipant.contact))

    if search:
        stmt = stmt.where(
            or_(
                Meeting.title.ilike(f"%{search}%"),
                Meeting.description.ilike(f"%{search}%")
            )
        )

    if status:
        stmt = stmt.where(Meeting.status == status)

    stmt = stmt.order_by(Meeting.meeting_date.desc()).offset(offset).limit(limit)
    result = await db.execute(stmt)
    meetings = result.scalars().all()
    return meetings


@router.post("", response_model=MeetingResponse, status_code=status.HTTP_201_CREATED)
async def create_meeting(
    meeting_data: MeetingCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Verify all participants belong to user
    if meeting_data.participant_ids:
        result = await db.execute(
            select(Contact).where(
                and_(Contact.user_id == current_user.id, Contact.id.in_(meeting_data.participant_ids))
            )
        )
        contacts = result.scalars().all()
        if len(contacts) != len(meeting_data.participant_ids):
            raise HTTPException(status_code=400, detail="One or more participants not found")

    meeting = Meeting(
        user_id=current_user.id,
        title=meeting_data.title,
        description=meeting_data.description,
        meeting_date=meeting_data.meeting_date,
        meeting_type=meeting_data.meeting_type,
        meeting_url=meeting_data.meeting_url,
        platform=meeting_data.platform,
        timezone=meeting_data.timezone,
        status=MeetingStatus.DRAFT,
    )
    db.add(meeting)
    await db.flush()

    # Add participants
    for contact_id in meeting_data.participant_ids:
        participant = MeetingParticipant(
            meeting_id=meeting.id,
            contact_id=contact_id,
            role="participant"
        )
        db.add(participant)

    await db.commit()
    await db.refresh(meeting)
    return meeting


@router.get("/{meeting_id}", response_model=MeetingDetailResponse)
async def get_meeting(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Meeting)
        .where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
        .options(selectinload(Meeting.participants).selectinload(MeetingParticipant.contact))
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return MeetingDetailResponse(
        id=meeting.id,
        user_id=meeting.user_id,
        title=meeting.title,
        description=meeting.description,
        meeting_date=meeting.meeting_date,
        meeting_type=meeting.meeting_type,
        meeting_url=meeting.meeting_url,
        platform=meeting.platform,
        timezone=meeting.timezone,
        status=meeting.status,
        transcript_id=meeting.transcript_id,
        summary_id=meeting.summary_id,
        created_at=meeting.created_at,
        updated_at=meeting.updated_at,
        participants=[
            ContactResponse.model_validate(p.contact)
            for p in (meeting.participants or [])
            if getattr(p, "contact", None) is not None
        ],
    )


@router.put("/{meeting_id}", response_model=MeetingResponse)
async def update_meeting(
    meeting_id: UUID,
    meeting_data: MeetingUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Meeting)
        .where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
        .options(selectinload(Meeting.participants))
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    update_data = meeting_data.model_dump(exclude_unset=True)
    participant_ids = update_data.pop("participant_ids", None)

    for key, value in update_data.items():
        setattr(meeting, key, value)

    # Update participants if provided
    if participant_ids is not None:
        # Remove existing participants
        for p in meeting.participants:
            await db.delete(p)
        # Add new participants
        for contact_id in participant_ids:
            participant = MeetingParticipant(meeting_id=meeting.id, contact_id=contact_id)
            db.add(participant)

    await db.commit()
    await db.refresh(meeting)
    return meeting


@router.delete("/{meeting_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_meeting(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    await db.delete(meeting)
    await db.commit()


@router.post("/{meeting_id}/upload", response_model=TranscriptResponse)
async def upload_transcript(
    meeting_id: UUID,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Verify meeting exists
    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    # Read file content
    file_content = await file.read()
    file_size = len(file_content)

    # Validate file
    is_valid, error = transcript_processor.validate_file(file.filename, file.content_type, file_size)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)

    # Save file
    file_path = transcript_processor.save_file(file_content, file.filename)

    # Create transcript record
    transcript = Transcript(
        meeting_id=meeting_id,
        user_id=current_user.id,
        filename=file.filename,
        file_type=file.content_type,
        file_size=file_size,
        storage_path=file_path,
        status=TranscriptStatus.EXTRACTING,
    )
    db.add(transcript)

    # Update meeting status
    meeting.status = MeetingStatus.PROCESSING
    meeting.transcript_id = transcript.id

    await db.commit()
    await db.refresh(transcript)

    # Process transcript asynchronously (in background)
    # For now, process synchronously
    try:
        raw_text = transcript_processor.extract_text(file_path, file.content_type)
        transcript.raw_text = raw_text
        transcript.status = TranscriptStatus.EXTRACTED

        # Generate summary
        summary_data = await gemini_service.generate_summary(raw_text, meeting.title)

        summary = MeetingSummary(
            meeting_id=meeting_id,
            user_id=current_user.id,
            overview=summary_data.overview,
            detailed_summary=summary_data.detailed_summary,
            topics=[t.model_dump() for t in summary_data.topics],
            decisions=summary_data.decisions,
            unresolved_questions=summary_data.unresolved_questions,
            key_takeaways=summary_data.key_takeaways,
            participants_mentioned=summary_data.participants_mentioned,
        )
        db.add(summary)
        meeting.summary_id = summary.id

        # Create memory chunks and embeddings
        memory_service = MemoryService(db)
        await memory_service.process_meeting_memory(meeting, summary, transcript)

        meeting.status = MeetingStatus.COMPLETED

    except Exception as e:
        transcript.status = TranscriptStatus.FAILED
        transcript.error_message = str(e)
        meeting.status = MeetingStatus.FAILED

    await db.commit()
    await db.refresh(transcript)
    return transcript


@router.get("/{meeting_id}/transcript", response_model=TranscriptResponse)
async def get_transcript(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Transcript).where(and_(Transcript.meeting_id == meeting_id, Transcript.user_id == current_user.id))
    )
    transcript = result.scalar_one_or_none()
    if not transcript:
        raise HTTPException(status_code=404, detail="Transcript not found")
    return transcript


@router.get("/{meeting_id}/transcript/text", response_model=TranscriptTextResponse)
async def get_transcript_text(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Transcript).where(and_(Transcript.meeting_id == meeting_id, Transcript.user_id == current_user.id))
    )
    transcript = result.scalar_one_or_none()
    if not transcript:
        raise HTTPException(status_code=404, detail="Transcript not found")
    return TranscriptTextResponse(transcript_id=transcript.id, raw_text=transcript.raw_text)


@router.post("/{meeting_id}/summarize", response_model=MeetingSummaryResponse)
async def generate_summary(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Get transcript
    result = await db.execute(
        select(Transcript).where(and_(Transcript.meeting_id == meeting_id, Transcript.user_id == current_user.id))
    )
    transcript = result.scalar_one_or_none()
    if not transcript or not transcript.raw_text:
        raise HTTPException(status_code=400, detail="No transcript available")

    # Get meeting
    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    # Generate summary
    summary_data = await gemini_service.generate_summary(transcript.raw_text, meeting.title)

    # Save or update summary
    result = await db.execute(
        select(MeetingSummary).where(MeetingSummary.meeting_id == meeting_id)
    )
    summary = result.scalar_one_or_none()

    if summary:
        summary.overview = summary_data.overview
        summary.detailed_summary = summary_data.detailed_summary
        summary.topics = [t.model_dump() for t in summary_data.topics]
        summary.decisions = summary_data.decisions
        summary.unresolved_questions = summary_data.unresolved_questions
        summary.key_takeaways = summary_data.key_takeaways
        summary.participants_mentioned = summary_data.participants_mentioned
    else:
        summary = MeetingSummary(
            meeting_id=meeting_id,
            user_id=current_user.id,
            overview=summary_data.overview,
            detailed_summary=summary_data.detailed_summary,
            topics=[t.model_dump() for t in summary_data.topics],
            decisions=summary_data.decisions,
            unresolved_questions=summary_data.unresolved_questions,
            key_takeaways=summary_data.key_takeaways,
            participants_mentioned=summary_data.participants_mentioned,
        )
        db.add(summary)
        meeting.summary_id = summary.id

    meeting.status = MeetingStatus.COMPLETED
    await db.commit()
    await db.refresh(summary)

    # Regenerate memory
    memory_service = MemoryService(db)
    await memory_service.process_meeting_memory(meeting, summary, transcript)

    return summary


@router.get("/{meeting_id}/summary", response_model=MeetingSummaryResponse)
async def get_summary(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(MeetingSummary).where(and_(MeetingSummary.meeting_id == meeting_id, MeetingSummary.user_id == current_user.id))
    )
    summary = result.scalar_one_or_none()
    if not summary:
        raise HTTPException(status_code=404, detail="Summary not found")
    return summary