"""
Phase 6: Smart Agenda Generator API

Endpoints:
POST /api/meetings/{meeting_id}/generate-agenda
GET /api/meetings/{meeting_id}/agenda
GET /api/agendas/{agenda_id}
PUT /api/agendas/{agenda_id}
PUT /api/agenda-items/{item_id}
"""

import uuid
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, Meeting, MeetingAgenda, MeetingAgendaItem
from app.schemas.schemas import (
    AgendaResponse, AgendaItemResponse, AgendaItemUpdate, AgendaGenerateRequest
)
from app.services.agenda_generator import AgendaGenerator, get_agenda_generator

router = APIRouter(prefix="/api/meetings", tags=["agenda"])


@router.post("/{meeting_id}/generate-agenda", response_model=AgendaResponse)
async def generate_agenda(
    meeting_id: UUID,
    request: AgendaGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    generator: AgendaGenerator = Depends(get_agenda_generator),
):
    """Generate a smart agenda for an upcoming meeting."""
    # Verify meeting ownership
    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    agenda = await generator.generate_agenda(
        meeting_id=meeting_id,
        user_id=current_user.id,
        purpose=request.purpose,
    )

    # Load agenda with items
    result = await db.execute(
        select(MeetingAgenda).where(MeetingAgenda.id == agenda.id)
    )
    agenda = result.scalar_one_or_none()
    return agenda


@router.get("/{meeting_id}/agenda", response_model=AgendaResponse)
async def get_agenda(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the agenda for a meeting."""
    result = await db.execute(
        select(MeetingAgenda).where(
            and_(MeetingAgenda.meeting_id == meeting_id, MeetingAgenda.user_id == current_user.id)
        )
    )
    agenda = result.scalar_one_or_none()
    if not agenda:
        raise HTTPException(status_code=404, detail="Agenda not found for this meeting")
    return agenda


@router.get("/agendas/{agenda_id}", response_model=AgendaResponse)
async def get_agenda_by_id(
    agenda_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get an agenda by ID."""
    result = await db.execute(
        select(MeetingAgenda).where(
            and_(MeetingAgenda.id == agenda_id, MeetingAgenda.user_id == current_user.id)
        )
    )
    agenda = result.scalar_one_or_none()
    if not agenda:
        raise HTTPException(status_code=404, detail="Agenda not found")
    return agenda


@router.put("/agendas/{agenda_id}", response_model=AgendaResponse)
async def update_agenda(
    agenda_id: UUID,
    update: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update an agenda."""
    result = await db.execute(
        select(MeetingAgenda).where(
            and_(MeetingAgenda.id == agenda_id, MeetingAgenda.user_id == current_user.id)
        )
    )
    agenda = result.scalar_one_or_none()
    if not agenda:
        raise HTTPException(status_code=404, detail="Agenda not found")

    if "agenda_content" in update:
        agenda.agenda_content = update["agenda_content"]
    if "status" in update:
        agenda.status = update["status"]

    agenda.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(agenda)
    return agenda


@router.put("/agenda-items/{item_id}", response_model=AgendaItemResponse)
async def update_agenda_item(
    item_id: UUID,
    update: AgendaItemUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update an agenda item."""
    result = await db.execute(
        select(MeetingAgendaItem)
        .join(MeetingAgendaItem.agenda)
        .where(
            and_(MeetingAgendaItem.id == item_id, MeetingAgenda.user_id == current_user.id)
        )
    )
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Agenda item not found")

    if update.description is not None:
        item.description = update.description
    if update.reason is not None:
        item.reason = update.reason
    if update.status is not None:
        item.status = update.status
    if update.order_index is not None:
        item.order_index = update.order_index

    await db.commit()
    await db.refresh(item)
    return item