"""MeetMind Live Capture Service
Handles capture sessions, WebSocket broadcasting, and persisting transcripts to meetings."""

import logging
import uuid
from datetime import datetime
from typing import Dict, Optional, Set
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class CaptureSession:
    def __init__(
        self,
        session_id: str,
        meeting_url: str = "",
        platform: str = "other",
        meeting_id: Optional[str] = None,
        user_id: Optional[str] = None,
        title: Optional[str] = None,
    ):
        self.session_id = session_id
        self.meeting_url = meeting_url
        self.platform = platform or "other"
        self.meeting_id = meeting_id
        self.user_id = user_id
        self.title = title
        self.started_at = datetime.utcnow()
        self.clients: Set[WebSocket] = set()
        self.is_active = True


class CaptureService:
    def __init__(self):
        self.active_sessions: Dict[str, CaptureSession] = {}

    async def start_capture(
        self,
        meeting_url: str = "",
        platform: str = "other",
        meeting_id: Optional[str] = None,
        user_id: Optional[str] = None,
        title: Optional[str] = None,
    ) -> str:
        session_id = str(uuid.uuid4())
        session = CaptureSession(
            session_id=session_id,
            meeting_url=meeting_url,
            platform=platform,
            meeting_id=meeting_id,
            user_id=user_id,
            title=title,
        )
        self.active_sessions[session_id] = session
        logger.info(
            f"Starting capture session {session_id} (platform={platform}, meeting_id={meeting_id}, user_id={user_id})"
        )
        return session_id

    def get_session(self, session_id: str) -> Optional[CaptureSession]:
        return self.active_sessions.get(session_id)

    def register_client(self, session_id: str, ws: WebSocket):
        session = self.active_sessions.get(session_id)
        if not session:
            # Allow late listeners / ad-hoc sessions
            session = CaptureSession(session_id=session_id)
            self.active_sessions[session_id] = session
        session.clients.add(ws)

    def unregister_client(self, session_id: str, ws: WebSocket):
        session = self.active_sessions.get(session_id)
        if session:
            session.clients.discard(ws)

    async def broadcast(self, session_id: str, message: dict):
        session = self.active_sessions.get(session_id)
        if not session:
            return
        dead = []
        for client in list(session.clients):
            try:
                await client.send_json(message)
            except Exception:
                dead.append(client)
        for d in dead:
            session.clients.discard(d)

    async def stop_capture(self, session_id: str) -> Optional[CaptureSession]:
        session = self.active_sessions.pop(session_id, None)
        if not session:
            logger.warning(f"Session {session_id} not found")
            return None
        session.is_active = False
        for client in list(session.clients):
            try:
                await client.send_json({"type": "capture_stopped", "session_id": session_id})
            except Exception:
                pass
        session.clients.clear()
        logger.info(f"Stopped capture session {session_id}")
        return session

    async def get_status(self) -> str:
        return "recording" if self.active_sessions else "idle"


capture_service = CaptureService()
