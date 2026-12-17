"""
Phase 3: Commitment API Routes

FastAPI endpoints for commitment tracking, monitoring, and notifications.
"""

from datetime import date, datetime
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends, Query, Body
from pydantic import BaseModel, Field

from backend.commitment_service import get_commitment_service, CommitmentService
from backend.commitment_models import (
    Commitment, CommitmentStatus, CommitmentRole, CommitmentMonitor,
    CommitmentChange, CommitmentExtractRequest
)


router = APIRouter(prefix="/commitments", tags=["commitments"])


# Request/Response models
class CommitmentCreate(BaseModel):
    description: str
    contact_id: str
    role: CommitmentRole = CommitmentRole.PROACTIVE
    deadline: Optional[date] = None
    priority: int = Field(ge=1, le=5, default=3)
    category: Optional[str] = None
    meeting_id: Optional[str] = None


class CommitmentUpdate(BaseModel):
    description: Optional[str] = None
    status: Optional[CommitmentStatus] = None
    deadline: Optional[date] = None
    priority: Optional[int] = Field(ge=1, le=5, default=3)
    category: Optional[str] = None
    notes: Optional[str] = None


class TranscriptUpload(BaseModel):
    contact_id: str
    meeting_id: Optional[str] = None
    meeting_date: Optional[date] = None
    file_path: Optional[str] = None  # For future: actual file upload


# Dependency
def get_service() -> CommitmentService:
    return get_commitment_service()


@router.post("/extract", response_model=List[Commitment])
async def extract_commitments(
    request: CommitmentExtractRequest,
    service: CommitmentService = Depends(get_service)
):
    """
    Extract commitments from a transcript.
    Uses Gemini if configured, falls back to pattern-based extraction.
    """
    commitments = service.process_transcript(
        request.transcript_text,
        request.contact_id,
        request.meeting_id,
        request.meeting_date
    )
    return commitments


@router.post("/", response_model=Commitment)
async def create_commitment(
    commit: CommitmentCreate,
    service: CommitmentService = Depends(get_service)
):
    """Create a new commitment manually."""
    new_commitment = Commitment(
        id=f"commit-{len(service.storage._commitments) + 1 if hasattr(service.storage, '_commitments') else 0}",
        contact_id=commit.contact_id,
        description=commit.description,
        role=commit.role,
        owner_is_me=commit.role == CommitmentRole.PROACTIVE,
        deadline=commit.deadline,
        status=CommitmentStatus.ACTIVE,
        priority=commit.priority,
        category=commit.category,
        source=type('Source', (), {
            'source_id': commit.meeting_id or 'manual',
            'source_type': 'meeting' if commit.meeting_id else 'manual',
            'transcript_segment': None,
            'confidence': 1.0
        })()
    )

    import uuid
    new_commitment.id = f"commit-{uuid.uuid4()}"

    return service.storage.save_commitment(new_commitment)


@router.get("/{commitment_id}", response_model=Commitment)
async def get_commitment(
    commitment_id: str,
    service: CommitmentService = Depends(get_service)
):
    """Get a specific commitment by ID."""
    commitment = service.storage.get_commitment(commitment_id)
    if not commitment:
        raise HTTPException(status_code=404, detail="Commitment not found")
    return commitment


@router.get("/contact/{contact_id}", response_model=List[Commitment])
async def get_contact_commitments(
    contact_id: str,
    status: Optional[CommitmentStatus] = Query(None),
    service: CommitmentService = Depends(get_service)
):
    """Get all commitments for a contact, optionally filtered by status."""
    commitments = service.storage.find_commitments_by_contact(contact_id)
    if status:
        commitments = [c for c in commitments if c.status == status]
    return commitments


@router.put("/{commitment_id}/complete", response_model=Commitment)
async def mark_completed(
    commitment_id: str,
    service: CommitmentService = Depends(get_service)
):
    """Mark a commitment as completed."""
    if not service.mark_completed(commitment_id):
        raise HTTPException(status_code=404, detail="Commitment not found")
    return service.storage.get_commitment(commitment_id)


@router.put("/{commitment_id}/cancel", response_model=Commitment)
async def mark_cancelled(
    commitment_id: str,
    reason: Optional[str] = Query(None),
    service: CommitmentService = Depends(get_service)
):
    """Mark a commitment as cancelled."""
    if not service.mark_cancelled(commitment_id, reason):
        raise HTTPException(status_code=404, detail="Commitment not found")
    return service.storage.get_commitment(commitment_id)


@router.patch("/{commitment_id}", response_model=Commitment)
async def update_commitment(
    commitment_id: str,
    update: CommitmentUpdate,
    service: CommitmentService = Depends(get_service)
):
    """Update a commitment's details."""
    commitment = service.storage.get_commitment(commitment_id)
    if not commitment:
        raise HTTPException(status_code=404, detail="Commitment not found")

    if update.description:
        commitment.description = update.description
    if update.status:
        commitment.status = update.status
    if update.deadline:
        commitment.deadline = update.deadline
    if update.priority:
        commitment.priority = update.priority
    if update.category:
        commitment.category = update.category
    if update.notes:
        commitment.notes = update.notes

    return service.storage.update_commitment(commitment)


@router.delete("/{commitment_id}", response_model=dict)
async def delete_commitment(
    commitment_id: str,
    service: CommitmentService = Depends(get_service)
):
    """Delete a commitment."""
    deleted = service.storage.delete_commitment(commitment_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Commitment not found")
    return {"message": "Commitment deleted successfully"}


@router.get("/monitor/{contact_id}", response_model=CommitmentMonitor)
async def get_monitor(
    contact_id: str,
    service: CommitmentService = Depends(get_service)
):
    """Get commitment overview for a contact."""
    return service.get_monitor(contact_id)


@router.get("/me/me", response_model=CommitmentMonitor)
async def get_my_overview(service: CommitmentService = Depends(get_service)):
    """Get overall commitment overview for the user."""
    return service.get_monitor()


@router.get("/upcoming", response_model=List[Commitment])
async def get_upcoming(
    days: int = Query(7, ge=1, le=30),
    service: CommitmentService = Depends(get_service)
):
    """Get upcoming deadlines within N days."""
    return service.get_upcoming_deadlines(days)


@router.get("/overdue", response_model=List[Commitment])
async def get_overdue(service: CommitmentService = Depends(get_service)):
    """Get overdue commitments."""
    return service.storage.find_overdue_commitments()


@router.get("/duplicates", response_model=List[tuple])
async def get_duplicates(
    threshold: int = Query(2, ge=1, le=5),
    service: CommitmentService = Depends(get_service)
):
    """Find potentially duplicate commitments."""
    return service.detect_duplicates(threshold)


@router.get("/changes", response_model=List[CommitmentChange])
async def get_changes(service: CommitmentService = Depends(get_service)):
    """Get recent commitment changes."""
    return service._changes[-20:]  # Last 20 changes