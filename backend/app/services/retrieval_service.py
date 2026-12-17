from typing import List, Optional, Tuple
from uuid import UUID
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from sqlalchemy.dialects.postgresql import VECTOR

from app.models.models import MemoryChunk, MemoryEmbedding, Meeting, Contact, MeetingParticipant
from app.services.gemini_service import gemini_service
from app.schemas.schemas import MemoryChunkResponse, MemorySearchResult


class RetrievalService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def search_memory(
        self,
        query: str,
        user_id: UUID,
        contact_id: Optional[UUID] = None,
        meeting_id: Optional[UUID] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        limit: int = 10,
        similarity_threshold: float = 0.7
    ) -> List[MemorySearchResult]:
        # Generate query embedding
        query_embedding = await gemini_service.generate_embedding(query)

        # Build base query
        stmt = (
            select(MemoryChunk, MemoryEmbedding.embedding.cosine_distance(query_embedding).label("distance"))
            .join(MemoryEmbedding, MemoryChunk.id == MemoryEmbedding.chunk_id)
            .where(MemoryChunk.user_id == user_id)
        )

        # Apply filters
        if contact_id:
            stmt = stmt.where(MemoryChunk.contact_id == contact_id)
        if meeting_id:
            stmt = stmt.where(MemoryChunk.meeting_id == meeting_id)
        if date_from:
            stmt = stmt.where(MemoryChunk.meeting_date >= date_from)
        if date_to:
            stmt = stmt.where(MemoryChunk.meeting_date <= date_to)

        # Order by similarity (cosine distance ascending = similarity descending)
        stmt = stmt.order_by("distance").limit(limit)

        result = await self.db.execute(stmt)
        rows = result.all()

        results = []
        for chunk, distance in rows:
            similarity = 1.0 - distance
            if similarity >= similarity_threshold:
                chunk_response = MemoryChunkResponse(
                    id=chunk.id,
                    user_id=chunk.user_id,
                    meeting_id=chunk.meeting_id,
                    contact_id=chunk.contact_id,
                    chunk_text=chunk.chunk_text,
                    source_type=chunk.source_type,
                    source_reference=chunk.source_reference,
                    meeting_date=chunk.meeting_date,
                    chunk_sequence=chunk.chunk_sequence,
                    created_at=chunk.created_at,
                )
                results.append(MemorySearchResult(chunk=chunk_response, similarity=similarity))

        return results

    async def get_contact_timeline(
        self,
        contact_id: UUID,
        user_id: UUID
    ) -> Tuple[Contact, List[Meeting]]:
        # Get contact
        contact_result = await self.db.execute(
            select(Contact).where(and_(Contact.id == contact_id, Contact.user_id == user_id))
        )
        contact = contact_result.scalar_one_or_none()
        if not contact:
            return None, []

        # Get meetings for this contact
        meetings_result = await self.db.execute(
            select(Meeting)
            .join(Meeting.participants)
            .where(and_(MeetingParticipant.contact_id == contact_id, Meeting.user_id == user_id))
            .order_by(Meeting.meeting_date.asc())
        )
        meetings = meetings_result.scalars().all()

        return contact, list(meetings)

    async def get_meeting_memory_chunks(
        self,
        meeting_id: UUID,
        user_id: UUID
    ) -> List[MemoryChunk]:
        result = await self.db.execute(
            select(MemoryChunk)
            .where(and_(MemoryChunk.meeting_id == meeting_id, MemoryChunk.user_id == user_id))
            .order_by(MemoryChunk.chunk_sequence)
        )
        return result.scalars().all()


async def get_retrieval_service(db: AsyncSession) -> RetrievalService:
    return RetrievalService(db)