import logging
from datetime import datetime
from typing import Optional
from uuid import UUID
from urllib.parse import urlsplit, urlunsplit
from fastapi import APIRouter, Request, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from jose import jwt, JWTError

from app.core.config import settings
from app.db.base import AsyncSessionLocal, get_db
from app.models.models import Meeting, MeetingStatus, User
from app.services.capture_service import capture_service
from app.services.stt_service import get_transcript_buffer, clear_transcript_buffer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/live-capture", tags=["live-capture"])


def _normalize_url(url: Optional[str]) -> str:
    if not url:
        return ""
    try:
        parts = urlsplit(url.strip())
        path = parts.path.rstrip("/")
        return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, "", ""))
    except Exception:
        return url.strip().rstrip("/").lower()


async def persist_live_transcript(session_id: str) -> Optional[str]:
    """Incrementally save the active session's transcript buffer to Supabase so the website updates live."""
    session = capture_service.get_session(session_id)
    if not session or not session.meeting_id or not session.user_id:
        return None
    buf = get_transcript_buffer(session_id)
    text = (buf.get_full_transcript() or "").strip()
    if not text:
        return None
    try:
        async with AsyncSessionLocal() as db:
            m_res = await db.execute(select(Meeting).where(Meeting.id == UUID(session.meeting_id)))
            meeting = m_res.scalar_one_or_none()
            u_res = await db.execute(select(User).where(User.id == UUID(session.user_id)))
            user = u_res.scalar_one_or_none()
            if not meeting or not user:
                return None
            from app.api.meetings import _upsert_transcript
            transcript = await _upsert_transcript(
                db=db,
                meeting=meeting,
                user=user,
                filename=f"live_capture_{session_id[:8]}.txt",
                file_type="text/plain",
                file_size=len(text.encode("utf-8")),
                storage_path=None,
                raw_text=text,
            )
            return str(transcript.id)
    except Exception as e:
        logger.warning(f"Incremental transcript sync failed for session {session_id}: {e}")
        return None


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
    Automatically matches an existing Meeting by meeting_url (or creates one right away)
    so live transcripts appear on the website while recording.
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
    matched_meeting: Optional[Meeting] = None

    if user:
        if meeting_id:
            try:
                m_res = await db.execute(
                    select(Meeting).where(
                        and_(Meeting.id == UUID(meeting_id), Meeting.user_id == user.id)
                    )
                )
                matched_meeting = m_res.scalar_one_or_none()
            except Exception:
                matched_meeting = None

        # Auto-match existing meeting by normalized meeting_url!
        if not matched_meeting and meeting_url:
            norm_target = _normalize_url(meeting_url)
            if norm_target:
                m_res = await db.execute(
                    select(Meeting).where(Meeting.user_id == user.id).order_by(Meeting.created_at.desc())
                )
                for m in m_res.scalars().all():
                    if _normalize_url(m.meeting_url) == norm_target:
                        matched_meeting = m
                        break

        # If still no match, create a meeting immediately so live transcripts show up right away
        if not matched_meeting:
            platform_label = (platform or "call").capitalize()
            auto_title = title or f"{platform_label} Meeting ({datetime.now().strftime('%b %d, %I:%M %p')})"
            matched_meeting = Meeting(
                user_id=user.id,
                title=auto_title,
                description="Captured live via MeetMind Extension",
                meeting_date=datetime.utcnow(),
                meeting_type="live_capture",
                meeting_url=meeting_url or None,
                platform=platform or "other",
                status=MeetingStatus.PROCESSING,
            )
            db.add(matched_meeting)
            await db.commit()
            await db.refresh(matched_meeting)

    session_id = await capture_service.start_capture(
        meeting_url=meeting_url,
        platform=platform or "other",
        meeting_id=str(matched_meeting.id) if matched_meeting else meeting_id,
        user_id=str(user.id) if user else None,
        title=matched_meeting.title if matched_meeting else title,
    )
    return {
        "session_id": session_id,
        "meeting_id": str(matched_meeting.id) if matched_meeting else meeting_id,
        "meeting_title": matched_meeting.title if matched_meeting else title,
        "platform": platform or "other",
    }


@router.post("/{session_id}/stop")
async def stop_capture(
    session_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Stop live capture, persist the full transcript to the linked Meeting,
    and automatically classify & assign tasks (notifying matched contact holders).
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
        if len(body_data.transcript_text.strip()) > len(transcript_text):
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
    session = capture_service.get_session(session_id)
    buf = get_transcript_buffer(session_id)
    return {
        "session_id": session_id,
        "meeting_id": session.meeting_id if session else None,
        "meeting_title": session.title if session else None,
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
                "meeting_title": s.title,
                "platform": s.platform,
                "meeting_url": s.meeting_url,
                "clients": len(s.clients),
                "started_at": s.started_at.isoformat(),
                "line_count": len(get_transcript_buffer(s.session_id).entries),
            }
            for s in capture_service.active_sessions.values()
        ],
    }
