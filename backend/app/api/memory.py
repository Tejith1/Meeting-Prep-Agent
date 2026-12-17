from typing import List, Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User
from app.schemas.schemas import MemorySearchRequest, MemorySearchResult, MemoryChunkResponse
from app.services.retrieval_service import RetrievalService

router = APIRouter(prefix="/api/memory", tags=["memory"])


@router.post("/search", response_model=List[MemorySearchResult])
async def search_memory(
    request: MemorySearchRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    retrieval = RetrievalService(db)
    results = await retrieval.search_memory(
        query=request.query,
        user_id=current_user.id,
        contact_id=request.contact_id,
        meeting_id=request.meeting_id,
        date_from=request.date_from,
        date_to=request.date_to,
        limit=request.limit,
        similarity_threshold=request.similarity_threshold
    )
    return results


@router.get("/contact/{contact_id}", response_model=List[MemoryChunkResponse])
async def get_contact_memory(
    contact_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Verify contact belongs to user
    from sqlalchemy import select, and_
    from app.models.models import Contact
    result = await db.execute(
        select(Contact).where(and_(Contact.id == contact_id, Contact.user_id == current_user.id))
    )
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    from app.models.models import MemoryChunk
    result = await db.execute(
        select(MemoryChunk)
        .where(and_(MemoryChunk.contact_id == contact_id, MemoryChunk.user_id == current_user.id))
        .order_by(MemoryChunk.meeting_date.desc())
        .limit(limit)
    )
    return result.scalars().all()


@router.get("/meeting/{meeting_id}", response_model=List[MemoryChunkResponse])
async def get_meeting_memory(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    from app.services.retrieval_service import RetrievalService
    retrieval = RetrievalService(db)
    chunks = await retrieval.get_meeting_memory_chunks(meeting_id, current_user.id)
    return chunks