from fastapi import APIRouter
from app.services.capture_service import CaptureService

router = APIRouter(prefix="/api/v1/live-capture", tags=["live-capture"])

capture_service = CaptureService()


@router.post("/start")
async def start_capture(meeting_url: str = "", platform: str = ""):
    """Start live capture for a meeting session"""
    session_id = await capture_service.start_capture(
        meeting_url=meeting_url,
        platform=platform
    )
    return {"session_id": session_id}


@router.post("/{session_id}/stop")
async def stop_capture(session_id: str):
    """Stop live capture for a session"""
    await capture_service.stop_capture(session_id)
    return {"status": "success"}


@router.get("/status")
async def get_status():
    """Get current capture status"""
    status = await capture_service.get_status()
    return {"status": status}