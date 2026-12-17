from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import selectinload

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import Contact, User, MeetingParticipant, Meeting, MemoryChunk
from app.schemas.schemas import ContactCreate, ContactUpdate, ContactResponse, ErrorResponse

router = APIRouter(prefix="/api/contacts", tags=["contacts"])


@router.get("", response_model=List[ContactResponse])
async def list_contacts(
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    stmt = select(Contact).where(Contact.user_id == current_user.id)

    if search:
        stmt = stmt.where(
            or_(
                Contact.full_name.ilike(f"%{search}%"),
                Contact.email.ilike(f"%{search}%"),
                Contact.company.ilike(f"%{search}%")
            )
        )

    stmt = stmt.order_by(Contact.updated_at.desc()).offset(offset).limit(limit)
    result = await db.execute(stmt)
    contacts = result.scalars().all()
    return contacts


@router.post("", response_model=ContactResponse, status_code=status.HTTP_201_CREATED)
async def create_contact(
    contact_data: ContactCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Check for duplicate email
    if contact_data.email:
        existing = await db.execute(
            select(Contact).where(
                and_(Contact.user_id == current_user.id, Contact.email == contact_data.email)
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Contact with this email already exists"
            )

    contact = Contact(
        user_id=current_user.id,
        **contact_data.model_dump()
    )
    db.add(contact)
    await db.commit()
    await db.refresh(contact)
    return contact


@router.get("/{contact_id}", response_model=ContactResponse)
async def get_contact(
    contact_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Contact).where(and_(Contact.id == contact_id, Contact.user_id == current_user.id))
    )
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    return contact


@router.put("/{contact_id}", response_model=ContactResponse)
async def update_contact(
    contact_id: UUID,
    contact_data: ContactUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Contact).where(and_(Contact.id == contact_id, Contact.user_id == current_user.id))
    )
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    update_data = contact_data.model_dump(exclude_unset=True)

    # Check email uniqueness if changed
    if "email" in update_data and update_data["email"]:
        existing = await db.execute(
            select(Contact).where(
                and_(Contact.user_id == current_user.id, Contact.email == update_data["email"], Contact.id != contact_id)
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Contact with this email already exists"
            )

    for key, value in update_data.items():
        setattr(contact, key, value)

    await db.commit()
    await db.refresh(contact)
    return contact


@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(
    contact_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Contact).where(and_(Contact.id == contact_id, Contact.user_id == current_user.id))
    )
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    await db.delete(contact)
    await db.commit()


@router.get("/{contact_id}/timeline")
async def get_contact_timeline(
    contact_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    from app.services.retrieval_service import RetrievalService
    retrieval = RetrievalService(db)
    contact, meetings = await retrieval.get_contact_timeline(contact_id, current_user.id)

    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    return {
        "contact": contact,
        "meetings": meetings,
        "total_meetings": len(meetings)
    }


@router.get("/{contact_id}/memory")
async def get_contact_memory(
    contact_id: UUID,
    query: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    from app.services.retrieval_service import RetrievalService
    from app.schemas.schemas import MemorySearchResult

    # Verify contact exists and belongs to user
    contact_result = await db.execute(
        select(Contact).where(and_(Contact.id == contact_id, Contact.user_id == current_user.id))
    )
    contact = contact_result.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    retrieval = RetrievalService(db)

    if query:
        results = await retrieval.search_memory(
            query=query,
            user_id=current_user.id,
            contact_id=contact_id,
            limit=limit
        )
        return {"query": query, "results": results}
    else:
        # Return all memory chunks for this contact
        chunks = await db.execute(
            select(MemoryChunk)
            .where(and_(MemoryChunk.contact_id == contact_id, MemoryChunk.user_id == current_user.id))
            .order_by(MemoryChunk.meeting_date.desc())
            .limit(limit)
        )
        return {"contact": contact, "chunks": chunks.scalars().all()}


