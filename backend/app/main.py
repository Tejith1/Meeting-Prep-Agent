from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.core.config import settings
from app.db.base import init_db
from app.api import (
    auth, contacts, meetings, memory, assistant, dashboard,
    processing, decisions, action_items, commitments, followups,
    gap_detector, personalization, agenda, relationship_intelligence,
    change_detection, weekly_reports, preparation, capture, notifications
)
from app.services.stt_service import stt_service, get_transcript_buffer
from app.services.capture_service import capture_service
from app.services.notification_hub import notification_hub
import os
import asyncio
import json
import logging

logger = logging.getLogger(__name__)

app = FastAPI(
    title="MeetMind API",
    description="AI-powered Personal Meeting Intelligence Agent with automatic meeting preparation",
    version="0.2.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers - Phase 1-4
app.include_router(auth.router)
app.include_router(contacts.router)
app.include_router(meetings.router)
app.include_router(meetings.transcripts_router)
app.include_router(memory.router)
app.include_router(assistant.router)
app.include_router(dashboard.router)

# Register routers - Phase 5 (Post-Meeting Intelligence)
app.include_router(processing.router)
app.include_router(decisions.router)
app.include_router(action_items.router)
app.include_router(commitments.router)
app.include_router(followups.router)

# Register routers - Phase 6 (Advanced AI Innovations)
app.include_router(gap_detector.router)
app.include_router(personalization.router)
app.include_router(agenda.router)
app.include_router(relationship_intelligence.router)
app.include_router(change_detection.router)
app.include_router(weekly_reports.router)

# Register routers - Phase 4 (Automatic Meeting Preparation) - NEW INTEGRATION
app.include_router(preparation.router)

# Register routers - Live Capture & Notifications (Phase 7)
app.include_router(capture.router)
app.include_router(notifications.router)

# Serve uploaded files
os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


@app.on_event("startup")
async def startup():
    await init_db()


@app.get("/")
async def root():
    return {"message": "MeetMind API", "version": "0.2.0", "phases": {
        "phase_1": "foundation-mvp (completed)",
        "phase_2": "persistent-memory (completed)",
        "phase_3": "commitment-intelligence (my work)",
        "phase_4": "meeting-preparation (my work)",
        "phase_5": "post-meeting-intelligence (friend's work)",
        "phase_6": "advanced-ai-innovations (friend's work)",
    }}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


# Live capture WebSocket endpoint with STT (streaming + broadcast + direct transcript ingestion)
@app.websocket("/ws/live-capture/{session_id}")
async def live_capture_websocket(websocket: WebSocket, session_id: str):
    if not session_id or session_id in ("null", "undefined"):
        await websocket.close(code=1008, reason="Invalid session_id")
        return

    await websocket.accept()
    logger.info(f"Live capture WebSocket connected for session {session_id}")

    capture_service.register_client(session_id, websocket)
    transcript_buffer = get_transcript_buffer(session_id)

    # Immediately send any existing transcript lines so late-joining UI/sidepanel catches up
    existing_text = transcript_buffer.get_full_transcript()
    if existing_text:
        try:
            await websocket.send_json({
                "type": "transcript_history",
                "text": existing_text,
                "entries": transcript_buffer.get_recent(200),
            })
        except Exception:
            pass

    audio_queue: asyncio.Queue = asyncio.Queue()
    ws_closed = False

    async def audio_generator():
        while not ws_closed:
            try:
                chunk = await asyncio.wait_for(audio_queue.get(), timeout=0.5)
                if chunk is None:
                    break
                yield chunk
            except asyncio.TimeoutError:
                continue

    async def run_transcription():
        try:
            async for result in stt_service.transcribe_stream(audio_generator()):
                if result.get("is_final") and result.get("text"):
                    transcript_buffer.add_entry(result.get("speaker", "Speaker 1"), result["text"], True)
                    await capture_service.broadcast(session_id, result)
                    # Persist live transcript incrementally so website pages show it immediately!
                    asyncio.create_task(capture.persist_live_transcript(session_id))
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Transcription task error: {e}")
            await capture_service.broadcast(session_id, {
                "type": "transcript",
                "speaker": "System",
                "text": f"[Transcription error: {str(e)}]",
                "is_final": True,
            })

    transcription_task = asyncio.create_task(run_transcription())

    try:
        while True:
            data = await websocket.receive()
            msg_type = data.get("type")
            if msg_type == "websocket.disconnect":
                logger.info(f"Live capture WebSocket disconnected for session {session_id}")
                break
            if "bytes" in data and data["bytes"]:
                await audio_queue.put(data["bytes"])
            elif "text" in data and data["text"]:
                try:
                    msg = json.loads(data["text"])
                    mtype = msg.get("type")
                    if mtype == "ping":
                        await websocket.send_json({"type": "pong"})
                    elif mtype == "get_transcript":
                        await websocket.send_json({
                            "type": "transcript_history",
                            "text": transcript_buffer.get_full_transcript(),
                            "entries": transcript_buffer.get_recent(200),
                        })
                    elif mtype == "transcript" and msg.get("text"):
                        speaker = msg.get("speaker") or "Speaker 1"
                        text = msg["text"].strip()
                        is_final = msg.get("is_final", True)
                        if is_final and text:
                            transcript_buffer.add_entry(speaker, text, True)
                            asyncio.create_task(capture.persist_live_transcript(session_id))
                        await capture_service.broadcast(session_id, {
                            "type": "transcript",
                            "speaker": speaker,
                            "text": text,
                            "is_final": is_final,
                        })
                except json.JSONDecodeError:
                    pass
    except WebSocketDisconnect:
        logger.info(f"Live capture WebSocket disconnected for session {session_id}")
    except Exception as e:
        logger.error(f"Live capture WebSocket error: {e}")
    finally:
        ws_closed = True
        capture_service.unregister_client(session_id, websocket)
        await audio_queue.put(None)
        try:
            await asyncio.wait_for(transcription_task, timeout=2.0)
        except Exception:
            transcription_task.cancel()


@app.websocket("/ws/notifications/{user_id}")
async def notifications_websocket(websocket: WebSocket, user_id: str):
    """Real-time push channel for meeting invites, forwarded contact messages, and assigned tasks."""
    await websocket.accept()
    notification_hub.register(user_id, websocket)
    try:
        while True:
            data = await websocket.receive()
            if data.get("type") == "websocket.disconnect":
                break
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.debug(f"Notifications WS closed for {user_id}: {e}")
    finally:
        notification_hub.unregister(user_id, websocket)


@app.get("/api/docs-test")
async def docs_test():
    return {"endpoints": [
        # Phase 1-4
        "POST /api/auth/register",
        "POST /api/auth/login",
        "GET /api/contacts",
        "POST /api/contacts",
        "GET /api/contacts/{id}",
        "PUT /api/contacts/{id}",
        "DELETE /api/contacts/{id}",
        "GET /api/meetings",
        "POST /api/meetings",
        "GET /api/meetings/{id}",
        "POST /api/meetings/{id}/upload",
        "GET /api/meetings/{id}/summary",
        "POST /api/assistant/chat",
        "POST /api/memory/search",
        # Phase 5
        "POST /api/meetings/{id}/process",
        "GET /api/meetings/{id}/processing-status",
        "GET /api/meetings/{id}/decisions",
        "POST /api/decisions/{id}/review",
        "GET /api/action-items/meeting/{id}",
        "POST /api/action-items",
        "PUT /api/action-items/{id}",
        "GET /api/commitments",
        "GET /api/commitments/{id}",
        "GET /api/commitments/{id}/history",
        "GET /api/commitments/changes",
        "GET /api/followups",
        "POST /api/followups/generate",
        "PUT /api/followups/{id}",
        "POST /api/followups/{id}/approve",
        # Phase 6
        "GET /api/contacts/{id}/gaps",
        "GET /api/preferences",
        "POST /api/preferences",
        "PUT /api/preferences/{id}",
        "DELETE /api/preferences/{id}",
        "GET /api/preferences/suggestions",
        "POST /api/meetings/{id}/generate-agenda",
        "GET /api/meetings/{id}/agenda",
        "GET /api/agendas/{id}",
        "PUT /api/agenda-items/{id}",
        "GET /api/contacts/{id}/insights",
        "GET /api/contacts/{id}/unresolved-topics",
        "GET /api/commitments/changes",
        "GET /api/commitments/{id}/timeline",
        "GET /api/reports/weekly",
        "POST /api/reports/weekly/generate",
        "POST /api/reports/weekly/auto-generate",
        # Phase 4 - Automatic Meeting Preparation (NEW)
        "GET /api/preparation/briefings/upcoming",
        "GET /api/preparation/briefings/next",
        "GET /api/preparation/check",
        "POST /api/preparation/trigger",
        # Phase 7 - Live Capture (NEW)
        "POST /api/v1/live-capture/start",
        "POST /api/v1/live-capture/{session_id}/stop",
        "GET /api/v1/live-capture/status",
        "WS /ws/live-capture/{session_id}",
    ]}