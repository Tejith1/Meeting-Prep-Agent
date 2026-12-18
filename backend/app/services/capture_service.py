"""MeetMind Live Capture Service
Handles WebSocket connections and live meeting transcription capture"""

import asyncio
import json
import logging
import uuid
from typing import Dict, Optional
from fastapi import WebSocket

from app.core.config import settings
from app.db.supabase_session import SupabaseAsyncSession

logger = logging.getLogger(__name__)


class CaptureService:
    def __init__(self):
        self.active_sessions: Dict[str, 'CaptureSession'] = {}
        self.ws_clients: Dict[str, Dict] = {}  # session_id -> {ws: WebSocket, tab_id: int}

    async def start_capture(self, meeting_url: str, platform: str) -> str:
        """Start a new live capture session"""
        session_id = str(uuid.uuid4())

        # Create new session
        session = CaptureSession(session_id, meeting_url, platform)
        self.active_sessions[session_id] = session

        # Set up WebSocket connection
        if session_id not in self.ws_clients:
            self.ws_clients[session_id] = {
                'ws': None,
                'tab_id': None
            }

        logger.info(f"Starting capture for session {session_id} (URL: {meeting_url})")
        return session_id

    async def stop_capture(self, session_id: str):
        """Stop a live capture session"""
        session = self.active_sessions.get(session_id)
        if not session:
            logger.warning(f"Session {session_id} not found")
            return

        logger.info(f"Stopping capture for session {session_id}")
        if session.ws:
            await session.ws.close()
            session.ws = None

        self.active_sessions.pop(session_id, None)

        # Clean up from ws_clients
        self.ws_clients.pop(session_id, None)

    async def get_status(self) -> str:
        """Get current capture status"""
        if self.active_sessions:
            return "recording"
        return "idle"


class CaptureSession:
    def __init__(self, session_id: str, meeting_url: str, platform: str):
        self.session_id = session_id
        self.meeting_url = meeting_url
        self.platform = platform
        self.ws: Optional[WebSocket] = None
        self.tab_id: Optional[int] = None
        self.is_active = True

    async def setup_ws(self, ws: WebSocket, tab_id: int):
        """Setup WebSocket connection"""
        self.ws = ws
        self.tab_id = tab_id
        self.is_active = True
        logger.info(f"WebSocket connected for session {self.session_id} (tab: {tab_id})")

    async def cleanup_ws(self):
        """Cleanup WebSocket connection"""
        if self.ws:
            await self.ws.close()
            self.ws = None
        self.is_active = False