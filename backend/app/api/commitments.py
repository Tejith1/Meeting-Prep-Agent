"""
Phase 5: Commitments API

Endpoints:
GET /api/commitments
GET /api/commitments/{commitment_id}
GET /api/commitments/{commitment_id}/history
GET /api/commitments/changes
PUT /api/commitments/{commitment_id}
"""

import uuid
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, Commitment, CommitmentEvent
from app.schemas.schemas import CommitmentResponse, CommitmentEventResponse, CommitmentHistoryResponse

router = APIRouter(prefix="/api/commitments", tags=["commitments"])


@router.get("", response_model=List[CommitmentResponse])
async def list_commitments(
    status: Optional[str] = Query(None),
    contact_id: Optional[UUID] = None,
    meeting_id: Optional[UUID] = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all commitments for the current user."""
    stmt = select(Commitment).where(Commitment.user_id == current_user.id)

    if status:
        stmt = stmt.where(Commitment.status == status)
    if contact_id:
        stmt = stmt.where(Commitment.contact_id == contact_id)
    if meeting_id:
        stmt = stmt.where(Commitment.meeting_id == meeting_id)

    stmt = stmt.order_by(Commitment.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{commitment_id}", response_model=CommitmentResponse)
async def get_commitment(
    commitment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific commitment."""
    result = await db.execute(
        select(Commitment).where(
            and_(Commitment.id == commitment_id, Commitment.user_id == current_user.id)
        )
    )
    commitment = result.scalar_one_or_none()
    if not commitment:
        raise HTTPException(status_code=404, detail="Commitment not found")
    return commitment


@router.get("/{commitment_id}/history", response_model=CommitmentHistoryResponse)
async def get_commitment_history(
    commitment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the full change history for a commitment."""
    # Verify commitment ownership
    result = await db.execute(
        select(Commitment).where(
            and_(Commitment.id == commitment_id, Commitment.user_id == current_user.id)
        )
    )
    commitment = result.scalar_one_or_none()
    if not commitment:
        raise HTTPException(status_code=404, detail="Commitment not found")

    # Get all events for this commitment
    result = await db.execute(
        select(CommitmentEvent).where(CommitmentEvent.commitment_id == str(commitment_id))
        .order_by(CommitmentEvent.created_at.asc())
    )
    events = result.scalars().all()

    return CommitmentHistoryResponse(
        commitment_id=commitment.id,
        description=commitment.description,
        events=events,
    )


@router.get("/changes", response_model=List[CommitmentEventResponse])
async def get_recent_changes(
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get recent commitment changes for the user."""
    # Get all user's commitment IDs
    result = await db.execute(
        select(Commitment.id).where(Commitment.user_id == current_user.id)
    )
    commitment_ids = [str(c) for c in result.scalars().all()]

    if not commitment_ids:
        return []

    result = await db.execute(
        select(CommitmentEvent)
        .where(CommitmentEvent.commitment_id.in_(commitment_ids))
        .order_by(CommitmentEvent.created_at.desc())
        .limit(limit)
    )
    return result.scalars().all()


@router.put("/{commitment_id}", response_model=CommitmentResponse)
async def update_commitment(
    commitment_id: UUID,
    update: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a commitment (with automatic change tracking)."""
    result = await db.execute(
        select(Commitment).where(
            and_(Commitment.id == commitment_id, Commitment.user_id == current_user.id)
        )
    )
    commitment = result.scalar_one_or_none()
    if not commitment:
        raise HTTPException(status_code=404, detail="Commitment not found")

    # Track changes
    for key, value in update.items():
        if hasattr(commitment, key):
            old_value = getattr(commitment, key)
            if old_value != value:
                event = CommitmentEvent(
                    id=uuid.uuid4(),
                    commitment_id=str(commitment_id),
                    event_type=f"{key}_changed",
                    previous_value={key: str(old_value) if old_value else None},
                    new_value={key: str(value) if value else None},
                    source_reference="manual_update",
                )
                db.add(event)
            setattr(commitment, key, value)

    commitment.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(commitment)
    return commitment


@router.delete("/{commitment_id}", status_code=204)
async def delete_commitment(
    commitment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a commitment."""
    result = await db.execute(
        select(Commitment).where(
            and_(Commitment.id == commitment_id, Commitment.user_id == current_user.id)
        )
    )
    commitment = result.scalar_one_or_none()
    if not commitment:
        raise HTTPException(status_code=404, detail="Commitment not found")

    await db.delete(commitment)
    await db.commit()