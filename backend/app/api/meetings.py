import asyncio
import logging
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import selectinload

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import (
    Meeting, Contact, User, MeetingParticipant, Transcript,
    MeetingSummary, TranscriptStatus, MeetingStatus
)
from app.schemas.schemas import (
    MeetingCreate, MeetingUpdate, MeetingResponse, MeetingDetailResponse,
    ContactResponse, TranscriptResponse, TranscriptTextResponse,
    TranscriptTextSubmit, MeetingSummaryResponse
)
from app.services.transcript_processor import transcript_processor
from app.services.gemini_service import gemini_service
from app.services.memory_service import MemoryService
from app.services.post_meeting_processor import PostMeetingProcessor
from app.services.notification_hub import notify_meeting_participants

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/meetings", tags=["meetings"])
transcripts_router = APIRouter(prefix="/api/transcripts", tags=["transcripts"])


async def _get_invited_meeting_ids(db: AsyncSession, user: User) -> set:
    """Return meeting IDs where this user's email matches a participant contact."""
    if not user.email:
        return set()
    email_lower = user.email.strip().lower()
    c_res = await db.execute(select(Contact))
    matching_contact_ids = {
        c.id for c in c_res.scalars().all() if c.email and c.email.strip().lower() == email_lower
    }
    if not matching_contact_ids:
        return set()
    p_res = await db.execute(
        select(MeetingParticipant).where(MeetingParticipant.contact_id.in_(list(matching_contact_ids)))
    )
    return {p.meeting_id for p in p_res.scalars().all()}


async def _user_can_view_meeting(db: AsyncSession, meeting: Meeting, user: User) -> bool:
    if str(meeting.user_id) == str(user.id):
        return True
    invited_ids = await _get_invited_meeting_ids(db, user)
    return meeting.id in invited_ids


async def _upsert_transcript(
    db: AsyncSession,
    meeting: Meeting,
    user: User,
    filename: str,
    file_type: str,
    file_size: int,
    storage_path: Optional[str],
    raw_text: str,
) -> Transcript:
    """Create or replace the transcript for a meeting (respecting unique meeting_id)."""
    res = await db.execute(
        select(Transcript).where(
            and_(Transcript.meeting_id == meeting.id, Transcript.user_id == user.id)
        )
    )
    transcript = res.scalar_one_or_none()
    if transcript:
        transcript.filename = filename
        transcript.file_type = file_type
        transcript.file_size = file_size
        transcript.storage_path = storage_path
        transcript.raw_text = raw_text
        transcript.status = TranscriptStatus.EXTRACTED
        transcript.error_message = None
        transcript.updated_at = datetime.utcnow()
    else:
        transcript = Transcript(
            meeting_id=meeting.id,
            user_id=user.id,
            filename=filename,
            file_type=file_type,
            file_size=file_size,
            storage_path=storage_path,
            raw_text=raw_text,
            status=TranscriptStatus.EXTRACTED,
        )
        db.add(transcript)
    await db.flush()
    meeting.transcript_id = transcript.id
    meeting.status = MeetingStatus.PROCESSING
    await db.commit()
    await db.refresh(transcript)
    return transcript


async def _run_auto_classification_pipeline(
    db: AsyncSession,
    meeting: Meeting,
    user: User,
    transcript: Transcript,
) -> Optional[dict]:
    """Generate summary and run post-meeting task classification pipeline."""
    # Ensure summary exists (with graceful fallback if summary call fails)
    summary_res = await db.execute(
        select(MeetingSummary).where(MeetingSummary.meeting_id == meeting.id)
    )
    summary = summary_res.scalar_one_or_none()
    try:
        summary_data = await gemini_service.generate_summary(transcript.raw_text, meeting.title)
        if summary:
            summary.overview = summary_data.overview
            summary.detailed_summary = summary_data.detailed_summary
            summary.topics = [t.model_dump() for t in summary_data.topics]
            summary.decisions = summary_data.decisions
            summary.unresolved_questions = summary_data.unresolved_questions
            summary.key_takeaways = summary_data.key_takeaways
            summary.participants_mentioned = summary_data.participants_mentioned
            summary.updated_at = datetime.utcnow()
        else:
            summary = MeetingSummary(
                meeting_id=meeting.id,
                user_id=user.id,
                overview=summary_data.overview,
                detailed_summary=summary_data.detailed_summary,
                topics=[t.model_dump() for t in summary_data.topics],
                decisions=summary_data.decisions,
                unresolved_questions=summary_data.unresolved_questions,
                key_takeaways=summary_data.key_takeaways,
                participants_mentioned=summary_data.participants_mentioned,
            )
            db.add(summary)
        await db.flush()
        meeting.summary_id = summary.id
        await db.commit()
    except Exception as e:
        logger.warning(f"Summary generation failed for meeting {meeting.id}: {e}")

    # Run full post-meeting processing pipeline (decisions, commitments, classified action items, memory, follow-up)
    try:
        processor = PostMeetingProcessor(db)
        job_id = await processor.start_processing(meeting.id, user.id, "full_pipeline")
        from uuid import UUID as _UUID
        pipeline_result = await processor.run_pipeline(_UUID(job_id))
        meeting.status = MeetingStatus.COMPLETED
        await db.commit()
        return pipeline_result
    except Exception as e:
        logger.warning(f"Post-meeting pipeline failed for meeting {meeting.id}: {e}")
        meeting.status = MeetingStatus.COMPLETED if meeting.summary_id else MeetingStatus.FAILED
        await db.commit()
        return {"error": str(e)}


@router.get("", response_model=List[MeetingResponse])
async def list_meetings(
    search: Optional[str] = Query(None),
    status: Optional[MeetingStatus] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    invited_ids = await _get_invited_meeting_ids(db, current_user)
    if invited_ids:
        stmt = select(Meeting).where(
            or_(Meeting.user_id == current_user.id, Meeting.id.in_(list(invited_ids)))
        )
    else:
        stmt = select(Meeting).where(Meeting.user_id == current_user.id)

    stmt = stmt.options(selectinload(Meeting.participants).selectinload(MeetingParticipant.contact))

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
    return result.scalars().all()


@router.post("", response_model=MeetingResponse, status_code=status.HTTP_201_CREATED)
async def create_meeting(
    meeting_data: MeetingCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    contacts: List[Contact] = []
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

    for contact_id in meeting_data.participant_ids:
        participant = MeetingParticipant(
            meeting_id=meeting.id,
            contact_id=contact_id,
            role="participant"
        )
        db.add(participant)

    await db.commit()
    await db.refresh(meeting)

    notified = []
    if contacts:
        try:
            notified = await notify_meeting_participants(db, meeting, current_user, contacts, is_update=False)
        except Exception as e:
            logger.warning(f"Failed to notify meeting participants: {e}")

    resp = MeetingResponse.model_validate(meeting)
    resp.notified_contacts = notified
    return resp


@router.get("/{meeting_id}", response_model=MeetingDetailResponse)
async def get_meeting(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Meeting)
        .where(Meeting.id == meeting_id)
        .options(selectinload(Meeting.participants).selectinload(MeetingParticipant.contact))
    )
    meeting = result.scalar_one_or_none()
    if not meeting or not await _user_can_view_meeting(db, meeting, current_user):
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
    update_data.pop("duration_minutes", None)  # Column not present in live Supabase schema
    participant_ids = update_data.pop("participant_ids", None)

    for key, value in update_data.items():
        setattr(meeting, key, value)

    if participant_ids is not None:
        for p in meeting.participants:
            await db.delete(p)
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
    auto_process: bool = Query(True),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    file_content = await file.read()
    file_size = len(file_content)
    filename = file.filename or "transcript.txt"
    content_type = file.content_type or "text/plain"

    is_valid, error = transcript_processor.validate_file(filename, content_type, file_size)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)

    file_path = transcript_processor.save_file(file_content, filename)

    try:
        raw_text = await asyncio.to_thread(transcript_processor.extract_text, file_path, content_type)
    except Exception as e:
        transcript_processor.delete_file(file_path)
        raise HTTPException(status_code=422, detail=f"Failed to extract transcript text: {e}")

    if not raw_text or not raw_text.strip():
        raise HTTPException(status_code=422, detail="No text could be extracted from the uploaded file")

    transcript = await _upsert_transcript(
        db=db,
        meeting=meeting,
        user=current_user,
        filename=filename,
        file_type=content_type,
        file_size=file_size,
        storage_path=file_path,
        raw_text=raw_text.strip(),
    )

    if auto_process:
        await _run_auto_classification_pipeline(db, meeting, current_user, transcript)

    await db.refresh(transcript)
    return transcript


@router.post("/{meeting_id}/transcript", response_model=TranscriptResponse)
async def submit_transcript_text(
    meeting_id: UUID,
    payload: TranscriptTextSubmit,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save pasted or live-recorded transcript text for a meeting/call and optionally classify tasks."""
    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    raw_text = payload.raw_text.strip()
    if not raw_text:
        raise HTTPException(status_code=400, detail="Transcript text cannot be empty")

    transcript = await _upsert_transcript(
        db=db,
        meeting=meeting,
        user=current_user,
        filename=payload.filename or "live_transcript.txt",
        file_type="text/plain",
        file_size=len(raw_text.encode("utf-8")),
        storage_path=None,
        raw_text=raw_text,
    )

    if payload.auto_process:
        await _run_auto_classification_pipeline(db, meeting, current_user, transcript)

    await db.refresh(transcript)
    return transcript


@router.get("/{meeting_id}/transcript", response_model=TranscriptResponse)
async def get_transcript(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    m_res = await db.execute(select(Meeting).where(Meeting.id == meeting_id))
    meeting = m_res.scalar_one_or_none()
    if not meeting or not await _user_can_view_meeting(db, meeting, current_user):
        raise HTTPException(status_code=404, detail="Meeting not found")
    result = await db.execute(select(Transcript).where(Transcript.meeting_id == meeting_id))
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
    m_res = await db.execute(select(Meeting).where(Meeting.id == meeting_id))
    meeting = m_res.scalar_one_or_none()
    if not meeting or not await _user_can_view_meeting(db, meeting, current_user):
        raise HTTPException(status_code=404, detail="Meeting not found")
    result = await db.execute(select(Transcript).where(Transcript.meeting_id == meeting_id))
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
    result = await db.execute(
        select(Transcript).where(and_(Transcript.meeting_id == meeting_id, Transcript.user_id == current_user.id))
    )
    transcript = result.scalar_one_or_none()
    if not transcript or not transcript.raw_text:
        raise HTTPException(status_code=400, detail="No transcript available")

    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    summary_data = await gemini_service.generate_summary(transcript.raw_text, meeting.title)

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
        summary.updated_at = datetime.utcnow()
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
        await db.flush()
        meeting.summary_id = summary.id

    meeting.status = MeetingStatus.COMPLETED
    await db.commit()
    await db.refresh(summary)

    try:
        memory_service = MemoryService(db)
        await memory_service.process_meeting_memory(meeting, summary, transcript)
        await db.commit()
    except Exception as e:
        logger.warning(f"Memory update failed for meeting {meeting_id}: {e}")

    return summary


@router.get("/{meeting_id}/summary", response_model=MeetingSummaryResponse)
async def get_summary(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    m_res = await db.execute(select(Meeting).where(Meeting.id == meeting_id))
    meeting = m_res.scalar_one_or_none()
    if not meeting or not await _user_can_view_meeting(db, meeting, current_user):
        raise HTTPException(status_code=404, detail="Meeting not found")
    result = await db.execute(select(MeetingSummary).where(MeetingSummary.meeting_id == meeting_id))
    summary = result.scalar_one_or_none()
    if not summary:
        raise HTTPException(status_code=404, detail="Summary not found")
    return summary


# ── Standalone /api/transcripts endpoints ──

@transcripts_router.get("")
async def list_transcripts(
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(Transcript).where(Transcript.user_id == current_user.id).order_by(Transcript.created_at.desc())
    )
    transcripts = res.scalars().all()

    m_res = await db.execute(select(Meeting).where(Meeting.user_id == current_user.id))
    meetings_by_id = {str(m.id): m for m in m_res.scalars().all()}

    items = []
    for t in transcripts:
        m = meetings_by_id.get(str(t.meeting_id))
        if search:
            q = search.lower()
            hay = f"{t.filename} {t.raw_text or ''} {m.title if m else ''}".lower()
            if q not in hay:
                continue
        items.append({
            "id": str(t.id),
            "meeting_id": str(t.meeting_id),
            "filename": t.filename,
            "file_type": t.file_type,
            "file_size": t.file_size,
            "status": t.status.value if hasattr(t.status, "value") else t.status,
            "preview": (t.raw_text or "")[:180],
            "char_count": len(t.raw_text or ""),
            "created_at": t.created_at.isoformat() if t.created_at else None,
            "meeting": {
                "title": m.title if m else "Untitled Meeting",
                "meeting_date": m.meeting_date.isoformat() if (m and m.meeting_date) else None,
                "platform": m.platform if m else None,
                "status": m.status.value if (m and hasattr(m.status, "value")) else (m.status if m else None),
            },
        })
    return items


@transcripts_router.get("/{transcript_id}", response_model=TranscriptResponse)
async def get_transcript_by_id(
    transcript_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(Transcript).where(and_(Transcript.id == transcript_id, Transcript.user_id == current_user.id))
    )
    transcript = res.scalar_one_or_none()
    if not transcript:
        raise HTTPException(status_code=404, detail="Transcript not found")
    return transcript


@transcripts_router.delete("/{transcript_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transcript(
    transcript_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(Transcript).where(and_(Transcript.id == transcript_id, Transcript.user_id == current_user.id))
    )
    transcript = res.scalar_one_or_none()
    if not transcript:
        raise HTTPException(status_code=404, detail="Transcript not found")

    if transcript.storage_path:
        transcript_processor.delete_file(transcript.storage_path)

    m_res = await db.execute(select(Meeting).where(Meeting.id == transcript.meeting_id))
    meeting = m_res.scalar_one_or_none()
    if meeting and str(meeting.transcript_id) == str(transcript.id):
        meeting.transcript_id = None

    await db.delete(transcript)
    await db.commit()
