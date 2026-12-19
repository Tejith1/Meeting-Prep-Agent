import logging
from datetime import datetime
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Request, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from jose import jwt, JWTError
from app.core.config import settings
from app.db.base import get_db
from app.models.models import Meeting, MeetingStatus, User
from app.services.capture_service import capture_service
from app.services.stt_service import get_transcript_buffer, clear_transcript_buffer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/live-capture", tags=["live-capture"])


class StopCaptureBody(BaseModel):
    transcript_text: Optional[str] = None
    meeting_id: Optional[str] = None
    title: Optional[str] = None
    auto_process: bool = True


async def _optional_user_from_request(request: Request, db: AsyncSession) -> Optional[User]:
    auth = request.headers.get("authorization") or ""
    if not auth.lower().startswith("bearer "):
        return None
    token = auth.split(" ", 1)[1].strip()
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            return None
        res = await db.execute(select(User).where(User.id == UUID(user_id)))
        return res.scalar_one_or_none()
    except (JWTError, ValueError, Exception):
        return None


@router.post("/start")
async def start_capture(
    request: Request,
    meeting_url: str = "",
    platform: str = "",
    meeting_id: Optional[str] = None,
    title: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """
    Start live capture for a meeting or call.
    Accepts parameters via query string OR JSON body so both popup and sidepanel work.
    """
    try:
        body = await request.json()
        if isinstance(body, dict):
            meeting_url = meeting_url or body.get("meeting_url", "")
            platform = platform or body.get("platform", "")
            meeting_id = meeting_id or body.get("meeting_id")
            title = title or body.get("title")
    except Exception:
        pass

    user = await _optional_user_from_request(request, db)

    session_id = await capture_service.start_capture(
        meeting_url=meeting_url,
        platform=platform or "other",
        meeting_id=meeting_id,
        user_id=str(user.id) if user else None,
        title=title,
    )
    return {
        "session_id": session_id,
        "meeting_id": meeting_id,
        "platform": platform or "other",
    }


@router.post("/{session_id}/stop")
async def stop_capture(
    session_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Stop live capture, persist the full transcript to a Meeting (auto-creating one if needed),
    and automatically classify tasks / decisions / commitments.
    """
    body_data = StopCaptureBody()
    try:
        raw = await request.json()
        if isinstance(raw, dict):
            body_data = StopCaptureBody(**raw)
    except Exception:
        pass

    session = await capture_service.stop_capture(session_id)
    buf = get_transcript_buffer(session_id)
    transcript_text = (buf.get_full_transcript() or "").strip()
    if body_data.transcript_text and body_data.transcript_text.strip():
        transcript_text = body_data.transcript_text.strip()

    user = await _optional_user_from_request(request, db)
    if not user and session and session.user_id:
        try:
            res = await db.execute(select(User).where(User.id == UUID(session.user_id)))
            user = res.scalar_one_or_none()
        except Exception:
            pass

    target_meeting_id = body_data.meeting_id or (session.meeting_id if session else None)
    saved_meeting_id = None
    saved_transcript_id = None
    processed = False
    stages = {}

    if transcript_text and user:
        from app.api.meetings import _upsert_transcript, _run_auto_classification_pipeline

        meeting = None
        if target_meeting_id:
            try:
                m_res = await db.execute(
                    select(Meeting).where(
                        and_(Meeting.id == UUID(target_meeting_id), Meeting.user_id == user.id)
                    )
                )
                meeting = m_res.scalar_one_or_none()
            except Exception:
                meeting = None

        if not meeting:
            platform_label = (session.platform if session else "call").capitalize()
            title = body_data.title or (session.title if session else None) or f"{platform_label} Meeting ({datetime.now().strftime('%b %d, %I:%M %p')})"
            meeting = Meeting(
                user_id=user.id,
                title=title,
                description="Captured automatically via MeetMind Live Capture",
                meeting_date=session.started_at if session else datetime.utcnow(),
                meeting_type="live_capture",
                meeting_url=session.meeting_url if session else None,
                platform=session.platform if session else "other",
                status=MeetingStatus.PROCESSING,
            )
            db.add(meeting)
            await db.commit()
            await db.refresh(meeting)

        transcript = await _upsert_transcript(
            db=db,
            meeting=meeting,
            user=user,
            filename=f"live_capture_{session_id[:8]}.txt",
            file_type="text/plain",
            file_size=len(transcript_text.encode("utf-8")),
            storage_path=None,
            raw_text=transcript_text,
        )
        saved_meeting_id = str(meeting.id)
        saved_transcript_id = str(transcript.id)

        if body_data.auto_process:
            res = await _run_auto_classification_pipeline(db, meeting, user, transcript)
            processed = res is not None and not res.get("error")
            stages = (res or {}).get("stages", {}) if isinstance(res, dict) else {}

    clear_transcript_buffer(session_id)

    return {
        "status": "success",
        "session_id": session_id,
        "meeting_id": saved_meeting_id,
        "transcript_id": saved_transcript_id,
        "transcript_length": len(transcript_text),
        "processed": processed,
        "stages": stages,
    }


@router.get("/{session_id}/transcript")
async def get_live_transcript(session_id: str):
    """Fetch the accumulated transcript text for an active capture session."""
    buf = get_transcript_buffer(session_id)
    return {
        "session_id": session_id,
        "entries": buf.get_recent(200),
        "text": buf.get_full_transcript(),
    }


@router.get("/status")
async def get_status():
    """Get current capture status and active sessions."""
    status = await capture_service.get_status()
    return {
        "status": status,
        "active_sessions": [
            {
                "session_id": s.session_id,
                "meeting_id": s.meeting_id,
                "platform": s.platform,
                "meeting_url": s.meeting_url,
                "clients": len(s.clients),
                "started_at": s.started_at.isoformat(),
            }
            for s in capture_service.active_sessions.values()
        ],
    }
