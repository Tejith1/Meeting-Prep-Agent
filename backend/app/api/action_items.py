"""
Phase 5: Action Items / Classified Tasks API

Endpoints:
GET    /api/action-items                    - List all user tasks with filters & enrichment
GET    /api/action-items/carryover/{mid}    - Open assigned tasks carried over into next meeting
GET    /api/action-items/meeting/{mid}      - Tasks extracted from a specific meeting
POST   /api/action-items                    - Create a task manually
GET    /api/action-items/{id}               - Get single task
PUT    /api/action-items/{id}               - Update task status/progress/owner/category/deadline
POST   /api/action-items/{id}/assign        - Assign task to a contact
DELETE /api/action-items/{id}               - Delete task
"""

import uuid
from typing import List, Optional, Dict
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, Meeting, Contact, ActionItem, MeetingParticipant
from app.schemas.schemas import ActionItemCreate, ActionItemResponse, ActionItemUpdate
from app.services.task_utils import (
    decode_task_meta,
    encode_task_meta,
    compute_progress_percent,
    is_task_overdue,
    normalize_category,
    normalize_task_type,
    build_task_schedule,
    DEFAULT_MINUTES_BY_TYPE,
)
from app.services.notification_hub import notify_task_assigned

router = APIRouter(prefix="/api/action-items", tags=["action-items"])


async def _enrich_action_items(
    db: AsyncSession,
    user_id: UUID,
    items: List[ActionItem],
    carryover_from_meeting_id: Optional[UUID] = None,
) -> List[ActionItemResponse]:
    if not items:
        return []

    contacts_res = await db.execute(select(Contact).where(Contact.user_id == user_id))
    contacts_map: Dict[str, str] = {str(c.id): c.full_name for c in contacts_res.scalars().all()}

    meetings_res = await db.execute(select(Meeting).where(Meeting.user_id == user_id))
    meetings_map: Dict[str, Meeting] = {str(m.id): m for m in meetings_res.scalars().all()}

    enriched: List[ActionItemResponse] = []
    for ai in items:
        meta = decode_task_meta(ai.source_reference)
        m = meetings_map.get(str(ai.meeting_id))
        owner_id_str = str(ai.owner_id) if ai.owner_id else None
        contact_id_str = str(ai.contact_id) if ai.contact_id else None
        owner_name = (
            contacts_map.get(owner_id_str)
            or meta.get("owner_name")
            or (contacts_map.get(contact_id_str) if contact_id_str else None)
        )
        t_type = meta.get("task_type") or ("assigned" if (owner_id_str or meta.get("owner_name")) else "discussed")
        overdue = is_task_overdue(ai.status, ai.deadline)
        is_carryover = (
            carryover_from_meeting_id is not None and str(ai.meeting_id) != str(carryover_from_meeting_id)
        )
        enriched.append(
            ActionItemResponse(
                id=ai.id,
                user_id=ai.user_id,
                meeting_id=ai.meeting_id,
                contact_id=ai.contact_id,
                commitment_id=ai.commitment_id,
                description=ai.description,
                owner_id=ai.owner_id,
                deadline=ai.deadline,
                priority=ai.priority,
                status=ai.status,
                source_reference=ai.source_reference,
                task_type=t_type,
                category=meta.get("category") or "other",
                owner_name=owner_name,
                meeting_title=m.title if m else None,
                meeting_date=m.meeting_date if m else None,
                source_excerpt=meta.get("excerpt"),
                estimated_minutes=meta.get("estimated_minutes") or DEFAULT_MINUTES_BY_TYPE.get(t_type, 30),
                scheduled_date=meta.get("scheduled_date"),
                progress_percent=compute_progress_percent(ai.status),
                is_overdue=overdue,
                is_carryover=is_carryover,
                created_at=ai.created_at,
                updated_at=ai.updated_at,
            )
        )
    return enriched


@router.get("/schedule")
async def get_task_schedule(
    meeting_id: Optional[UUID] = Query(None),
    owner_id: Optional[UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return a prioritized chronological 'What To Do' schedule covering assigned tasks, discussed tasks, and milestones."""
    stmt = select(ActionItem).where(ActionItem.user_id == current_user.id)
    if meeting_id:
        stmt = stmt.where(ActionItem.meeting_id == meeting_id)
    if owner_id:
        stmt = stmt.where(ActionItem.owner_id == owner_id)
    result = await db.execute(stmt)
    enriched = await _enrich_action_items(db, current_user.id, result.scalars().all())
    return build_task_schedule(enriched)


@router.get("", response_model=List[ActionItemResponse])
async def list_all_action_items(
    status: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    task_type: Optional[str] = Query(None),
    owner_id: Optional[UUID] = Query(None),
    meeting_id: Optional[UUID] = Query(None),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all action items/tasks/milestones for the current user across all meetings."""
    stmt = select(ActionItem).where(ActionItem.user_id == current_user.id)
    if meeting_id:
        stmt = stmt.where(ActionItem.meeting_id == meeting_id)
    if owner_id:
        stmt = stmt.where(ActionItem.owner_id == owner_id)
    if status and status != "overdue":
        stmt = stmt.where(ActionItem.status == status)
    stmt = stmt.order_by(ActionItem.created_at.desc())

    result = await db.execute(stmt)
    items = result.scalars().all()
    enriched = await _enrich_action_items(db, current_user.id, items)

    if status == "overdue":
        enriched = [e for e in enriched if e.is_overdue]
    if task_type:
        tt_norm = normalize_task_type(task_type)
        enriched = [e for e in enriched if e.task_type == tt_norm]
    if category:
        cat_norm = normalize_category(category)
        enriched = [e for e in enriched if (e.category or "other") == cat_norm]
    if search:
        q = search.strip().lower()
        enriched = [
            e for e in enriched
            if q in (e.description or "").lower()
            or q in (e.owner_name or "").lower()
            or q in (e.meeting_title or "").lower()
            or q in (e.category or "").lower()
            or q in (e.task_type or "").lower()
        ]
    return enriched


@router.get("/carryover/{meeting_id}", response_model=List[ActionItemResponse])
async def get_carryover_tasks(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get open assigned tasks from previous meetings to display inside the next meeting.
    Prioritizes tasks linked to this meeting's participants, plus other open user tasks from earlier meetings.
    """
    m_res = await db.execute(
        select(Meeting).where(and_(Meeting.id == meeting_id, Meeting.user_id == current_user.id))
    )
    meeting = m_res.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    # Gather participant IDs of this meeting
    p_res = await db.execute(
        select(MeetingParticipant).where(MeetingParticipant.meeting_id == meeting_id)
    )
    participant_contact_ids = {str(p.contact_id) for p in p_res.scalars().all()}

    # Get all open tasks from other meetings
    res = await db.execute(
        select(ActionItem).where(ActionItem.user_id == current_user.id)
    )
    all_items = res.scalars().all()

    open_statuses = {"pending", "in_progress", "blocked", "review", "overdue"}
    relevant: List[ActionItem] = []
    other_open: List[ActionItem] = []

    for ai in all_items:
        if str(ai.meeting_id) == str(meeting_id):
            continue
        if (ai.status or "pending").lower() not in open_statuses:
            continue
        owner_match = ai.owner_id and str(ai.owner_id) in participant_contact_ids
        contact_match = ai.contact_id and str(ai.contact_id) in participant_contact_ids
        if owner_match or contact_match:
            relevant.append(ai)
        else:
            other_open.append(ai)

    # Sort participant-matched first, then remaining open tasks from previous meetings
    combined = relevant + other_open
    # Keep newest/highest priority first within each group
    combined_sorted = sorted(
        relevant, key=lambda x: (x.priority or 3, x.created_at or datetime.min)
    ) + sorted(
        other_open, key=lambda x: (x.priority or 3, x.created_at or datetime.min)
    )
    return await _enrich_action_items(db, current_user.id, combined_sorted, carryover_from_meeting_id=meeting_id)


@router.get("/meeting/{meeting_id}", response_model=List[ActionItemResponse])
async def get_meeting_action_items(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all action items for a specific meeting."""
    # Gather participant IDs of this meeting + allow invited users
    m_res = await db.execute(select(Meeting).where(Meeting.id == meeting_id))
    meeting = m_res.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    from app.api.meetings import _user_can_view_meeting
    if not await _user_can_view_meeting(db, meeting, current_user):
        raise HTTPException(status_code=404, detail="Meeting not found")

    result = await db.execute(
        select(ActionItem)
        .where(ActionItem.meeting_id == meeting_id)
        .order_by(ActionItem.priority.asc(), ActionItem.created_at.asc())
    )
    return await _enrich_action_items(db, meeting.user_id, result.scalars().all())


@router.post("", response_model=ActionItemResponse)
async def create_action_item(
    action_item: ActionItemCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new classified action item / task."""
    result = await db.execute(
        select(Meeting).where(and_(Meeting.id == action_item.meeting_id, Meeting.user_id == current_user.id))
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Meeting not found")

    owner_name = None
    owner_contact = None
    if action_item.owner_id:
        contact = await db.get(Contact, action_item.owner_id)
        if contact and str(contact.user_id) == str(current_user.id):
            owner_name = contact.full_name
            owner_contact = contact

    t_type = normalize_task_type(action_item.task_type, has_owner=bool(owner_name or action_item.owner_id))
    src_ref = encode_task_meta(
        category=action_item.category or "other",
        excerpt=action_item.source_reference,
        owner_name=owner_name,
        task_type=t_type,
        estimated_minutes=action_item.estimated_minutes or DEFAULT_MINUTES_BY_TYPE.get(t_type, 30),
        scheduled_date=action_item.scheduled_date,
    )

    ai = ActionItem(
        id=uuid.uuid4(),
        user_id=current_user.id,
        meeting_id=action_item.meeting_id,
        contact_id=action_item.contact_id or action_item.owner_id,
        commitment_id=action_item.commitment_id,
        description=action_item.description.strip(),
        owner_id=action_item.owner_id,
        deadline=action_item.deadline,
        priority=action_item.priority,
        status=action_item.status or "pending",
        source_reference=src_ref,
    )
    db.add(ai)
    await db.commit()
    await db.refresh(ai)
    if owner_contact:
        m_obj = await db.get(Meeting, action_item.meeting_id)
        if m_obj:
            try:
                await notify_task_assigned(
                    db, ai.description, m_obj, str(current_user.id), owner_contact,
                    category=action_item.category, deadline=ai.deadline,
                    assigner_name=current_user.full_name or current_user.email,
                    assigner_email=current_user.email,
                )
            except Exception:
                pass
    return (await _enrich_action_items(db, current_user.id, [ai]))[0]


@router.get("/{action_item_id}", response_model=ActionItemResponse)
async def get_action_item(
    action_item_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ActionItem).where(
            and_(ActionItem.id == action_item_id, ActionItem.user_id == current_user.id)
        )
    )
    ai = result.scalar_one_or_none()
    if not ai:
        raise HTTPException(status_code=404, detail="Action item not found")
    return (await _enrich_action_items(db, current_user.id, [ai]))[0]


@router.put("/{action_item_id}", response_model=ActionItemResponse)
async def update_action_item(
    action_item_id: UUID,
    update: ActionItemUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ActionItem).where(
            and_(ActionItem.id == action_item_id, ActionItem.user_id == current_user.id)
        )
    )
    ai = result.scalar_one_or_none()
    if not ai:
        raise HTTPException(status_code=404, detail="Action item not found")

    meta = decode_task_meta(ai.source_reference)
    fields_set = update.model_fields_set

    reassigned_contact = None
    old_owner_id = str(ai.owner_id) if ai.owner_id else None
    if update.description is not None:
        ai.description = update.description
    if "owner_id" in fields_set:
        ai.owner_id = update.owner_id
        if update.owner_id:
            contact = await db.get(Contact, update.owner_id)
            meta["owner_name"] = contact.full_name if contact else meta.get("owner_name")
            if not ai.contact_id:
                ai.contact_id = update.owner_id
            if str(update.owner_id) != old_owner_id:
                reassigned_contact = contact
        else:
            meta["owner_name"] = None
    if "contact_id" in fields_set:
        ai.contact_id = update.contact_id
    if "deadline" in fields_set:
        ai.deadline = update.deadline
    if update.priority is not None:
        ai.priority = update.priority
    if update.status is not None:
        ai.status = update.status
    if update.task_type is not None:
        meta["task_type"] = normalize_task_type(update.task_type, has_owner=bool(ai.owner_id))
    if update.estimated_minutes is not None:
        meta["estimated_minutes"] = update.estimated_minutes
    if "scheduled_date" in fields_set:
        meta["scheduled_date"] = update.scheduled_date
    if update.category is not None:
        meta["category"] = normalize_category(update.category)
    if update.source_excerpt is not None:
        meta["excerpt"] = update.source_excerpt
    if update.progress_note is not None:
        meta["progress_note"] = update.progress_note

    ai.source_reference = encode_task_meta(
        category=meta.get("category"),
        excerpt=meta.get("excerpt"),
        progress_note=meta.get("progress_note"),
        owner_name=meta.get("owner_name"),
        task_type=meta.get("task_type") or ("assigned" if ai.owner_id else "discussed"),
        estimated_minutes=meta.get("estimated_minutes"),
        scheduled_date=meta.get("scheduled_date"),
    )
    ai.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(ai)
    if reassigned_contact:
        m_obj = await db.get(Meeting, ai.meeting_id)
        if m_obj:
            try:
                await notify_task_assigned(
                    db, ai.description, m_obj, str(current_user.id), reassigned_contact,
                    category=meta.get("category"), deadline=ai.deadline,
                    assigner_name=current_user.full_name or current_user.email,
                    assigner_email=current_user.email,
                )
            except Exception:
                pass
    return (await _enrich_action_items(db, current_user.id, [ai]))[0]


@router.post("/{action_item_id}/assign", response_model=ActionItemResponse)
async def assign_action_item(
    action_item_id: UUID,
    owner_id: Optional[UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await update_action_item(
        action_item_id=action_item_id,
        update=ActionItemUpdate(owner_id=owner_id, contact_id=owner_id),
        db=db,
        current_user=current_user,
    )


@router.delete("/{action_item_id}", status_code=204)
async def delete_action_item(
    action_item_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ActionItem).where(
            and_(ActionItem.id == action_item_id, ActionItem.user_id == current_user.id)
        )
    )
    ai = result.scalar_one_or_none()
    if not ai:
        raise HTTPException(status_code=404, detail="Action item not found")

    await db.delete(ai)
    await db.commit()
