"""
Phase 5: Action Items API

Endpoints:
GET /api/action-items/meeting/{meeting_id}
POST /api/action-items
GET /api/action-items/{action_item_id}
PUT /api/action-items/{action_item_id}
"""

import uuid
from typing import List
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, Meeting, ActionItem
from app.schemas.schemas import ActionItemResponse, ActionItemUpdate

router = APIRouter(prefix="/api/action-items", tags=["action-items"])


@router.get("/meeting/{meeting_id}", response_model=List[ActionItemResponse])
async def get_meeting_action_items(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all action items for a meeting."""
    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Meeting not found")

    result = await db.execute(
        select(ActionItem).where(ActionItem.meeting_id == meeting_id)
    )
    return result.scalars().all()


@router.post("", response_model=ActionItemResponse)
async def create_action_item(
    action_item: ActionItemResponse,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new action item."""
    # Verify meeting ownership
    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == action_item.meeting_id, Meeting.user_id == current_user.id))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Meeting not found")

    ai = ActionItem(
        id=uuid.uuid4(),
        user_id=current_user.id,
        meeting_id=action_item.meeting_id,
        contact_id=action_item.contact_id,
        commitment_id=action_item.commitment_id,
        description=action_item.description,
        owner_id=action_item.owner_id,
        deadline=action_item.deadline,
        priority=action_item.priority,
        status=action_item.status,
        source_reference=action_item.source_reference,
    )
    db.add(ai)
    await db.commit()
    await db.refresh(ai)
    return ai


@router.get("/{action_item_id}", response_model=ActionItemResponse)
async def get_action_item(
    action_item_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific action item."""
    result = await db.execute(
        select(ActionItem).join(ActionItem.meeting).where(
            and_(ActionItem.id == action_item_id, ActionItem.meeting.has(user_id=current_user.id))
        )
    )
    ai = result.scalar_one_or_none()
    if not ai:
        raise HTTPException(status_code=404, detail="Action item not found")
    return ai


@router.put("/{action_item_id}", response_model=ActionItemResponse)
async def update_action_item(
    action_item_id: UUID,
    update: ActionItemUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update an action item."""
    result = await db.execute(
        select(ActionItem).join(ActionItem.meeting).where(
            and_(ActionItem.id == action_item_id, ActionItem.meeting.has(user_id=current_user.id))
        )
    )
    ai = result.scalar_one_or_none()
    if not ai:
        raise HTTPException(status_code=404, detail="Action item not found")

    if update.description is not None:
        ai.description = update.description
    if update.owner_id is not None:
        ai.owner_id = update.owner_id
    if update.deadline is not None:
        ai.deadline = update.deadline
    if update.priority is not None:
        ai.priority = update.priority
    if update.status is not None:
        ai.status = update.status

    ai.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(ai)
    return ai


@router.delete("/{action_item_id}", status_code=204)
async def delete_action_item(
    action_item_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete an action item."""
    result = await db.execute(
        select(ActionItem).join(ActionItem.meeting).where(
            and_(ActionItem.id == action_item_id, ActionItem.meeting.has(user_id=current_user.id))
        )
    )
    ai = result.scalar_one_or_none()
    if not ai:
        raise HTTPException(status_code=404, detail="Action item not found")

    await db.delete(ai)
    await db.commit()