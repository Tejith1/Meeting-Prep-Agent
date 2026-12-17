import json
import math
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.models.models import MemoryChunk, MemoryEmbedding, Meeting, Contact, MeetingParticipant
from app.services.gemini_service import gemini_service
from app.schemas.schemas import MemoryChunkResponse, MemorySearchResult


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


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

        # Fetch matching memory chunks via Supabase session
        stmt = select(MemoryChunk).where(MemoryChunk.user_id == user_id)
        if contact_id:
            stmt = stmt.where(MemoryChunk.contact_id == contact_id)
        if meeting_id:
            stmt = stmt.where(MemoryChunk.meeting_id == meeting_id)
        if date_from:
            stmt = stmt.where(MemoryChunk.meeting_date >= date_from)
        if date_to:
            stmt = stmt.where(MemoryChunk.meeting_date <= date_to)

        chunk_res = await self.db.execute(stmt)
        chunks = chunk_res.scalars().all()
        if not chunks:
            return []

        chunk_ids = [c.id for c in chunks]
        emb_res = await self.db.execute(
            select(MemoryEmbedding).where(MemoryEmbedding.chunk_id.in_(chunk_ids))
        )
        emb_by_chunk = {e.chunk_id: e for e in emb_res.scalars().all()}

        scored: List[tuple[MemoryChunk, float]] = []
        for chunk in chunks:
            emb_obj = emb_by_chunk.get(chunk.id)
            if not emb_obj:
                continue
            vec = emb_obj.embedding
            if isinstance(vec, str):
                vec = json.loads(vec)
            similarity = _cosine_similarity(query_embedding, vec)
            if similarity >= similarity_threshold:
                scored.append((chunk, similarity))

        scored.sort(key=lambda item: item[1], reverse=True)
        scored = scored[:limit]

        results = []
        for chunk, similarity in scored:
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
    ) -> List[dict]:
        # Verify contact belongs to user
        contact_result = await self.db.execute(
            select(Contact).where(and_(Contact.id == contact_id, Contact.user_id == user_id))
        )
        contact = contact_result.scalar_one_or_none()
        if not contact:
            return []

        # Get meetings with this contact
        meetings_result = await self.db.execute(
            select(Meeting)
            .join(Meeting.participants)
            .where(and_(MeetingParticipant.contact_id == contact_id, Meeting.user_id == user_id))
            .order_by(Meeting.meeting_date.asc())
        )
        meetings = meetings_result.scalars().all()

        return meetings

    async def get_meeting_memory(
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
