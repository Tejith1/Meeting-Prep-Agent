from typing import List, Optional
from uuid import UUID
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
import uuid

from app.models.models import (
    MemoryChunk, MemoryEmbedding, Meeting, MeetingSummary,
    Contact, Transcript
)
from app.services.gemini_service import gemini_service


class MemoryService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _chunk_text(
        self,
        text: str,
        chunk_size: int = 1000,
        overlap: int = 200
    ) -> List[str]:
        if len(text) <= chunk_size:
            return [text]

        chunks = []
        start = 0
        while start < len(text):
            end = start + chunk_size
            if end >= len(text):
                chunks.append(text[start:])
                break

            # Try to break at sentence boundary
            last_period = text.rfind(".", start, end)
            last_newline = text.rfind("\n", start, end)
            break_point = max(last_period, last_newline)

            if break_point > start:
                end = break_point + 1

            chunks.append(text[start:end])
            start = end - overlap

        return chunks

    async def create_memory_chunks_from_meeting(
        self,
        meeting: Meeting,
        summary: MeetingSummary,
        transcript: Optional[Transcript] = None
    ) -> List[MemoryChunk]:
        chunks = []

        # Chunk 1: Overview
        if summary.overview:
            chunks.append({
                "text": summary.overview,
                "source_type": "summary_overview",
                "source_reference": f"summary:{meeting.id}:overview",
            })

        # Chunk 2: Detailed summary
        if summary.detailed_summary:
            chunks.append({
                "text": summary.detailed_summary,
                "source_type": "summary_detailed",
                "source_reference": f"summary:{meeting.id}:detailed",
            })

        # Chunk 3: Topics
        for i, topic in enumerate(summary.topics):
            topic_text = f"Topic: {topic.get('title', '')}. {topic.get('description', '')}"
            if topic_text.strip():
                chunks.append({
                    "text": topic_text,
                    "source_type": "summary_topic",
                    "source_reference": f"summary:{meeting.id}:topic:{i}",
                })

        # Chunk 4: Decisions
        for i, decision in enumerate(summary.decisions):
            chunks.append({
                "text": f"Decision: {decision}",
                "source_type": "summary_decision",
                "source_reference": f"summary:{meeting.id}:decision:{i}",
            })

        # Chunk 5: Key takeaways
        for i, takeaway in enumerate(summary.key_takeaways):
            chunks.append({
                "text": f"Key takeaway: {takeaway}",
                "source_type": "summary_takeaway",
                "source_reference": f"summary:{meeting.id}:takeaway:{i}",
            })

        # Chunk 6: Unresolved questions
        for i, question in enumerate(summary.unresolved_questions):
            chunks.append({
                "text": f"Unresolved question: {question}",
                "source_type": "summary_question",
                "source_reference": f"summary:{meeting.id}:question:{i}",
            })

        # Chunk 7: Transcript segments (if available)
        if transcript and transcript.raw_text:
            transcript_chunks = self._chunk_text(transcript.raw_text)
            for i, chunk_text in enumerate(transcript_chunks):
                chunks.append({
                    "text": chunk_text,
                    "source_type": "transcript",
                    "source_reference": f"transcript:{transcript.id}:chunk:{i}",
                })

        # Create MemoryChunk records
        memory_chunks = []
        for seq, chunk_data in enumerate(chunks):
            mc = MemoryChunk(
                id=uuid.uuid4(),
                user_id=meeting.user_id,
                meeting_id=meeting.id,
                contact_id=meeting.participants[0].contact_id if meeting.participants else None,
                chunk_text=chunk_data["text"],
                source_type=chunk_data["source_type"],
                source_reference=chunk_data["source_reference"],
                meeting_date=meeting.meeting_date,
                chunk_sequence=seq,
            )
            self.db.add(mc)
            memory_chunks.append(mc)

        await self.db.flush()
        return memory_chunks

    async def generate_embeddings_for_chunks(self, chunks: List[MemoryChunk]) -> List[MemoryEmbedding]:
        import logging
        logger = logging.getLogger(__name__)
        embeddings = []
        for chunk in chunks:
            try:
                embedding_vector = await gemini_service.generate_embedding(chunk.chunk_text)
                embedding = MemoryEmbedding(
                    id=uuid.uuid4(),
                    chunk_id=chunk.id,
                    embedding=embedding_vector,
                    model_name=gemini_service.embedding_model,
                )
                self.db.add(embedding)
                embeddings.append(embedding)
            except Exception as e:
                logger.warning(f"Skipping embedding for chunk {chunk.id}: {e}")

        if embeddings:
            await self.db.flush()
        return embeddings

    async def process_meeting_memory(
        self,
        meeting: Meeting,
        summary: MeetingSummary,
        transcript: Optional[Transcript] = None
    ) -> tuple[List[MemoryChunk], List[MemoryEmbedding]]:
        chunks = await self.create_memory_chunks_from_meeting(meeting, summary, transcript)
        embeddings = await self.generate_embeddings_for_chunks(chunks)
        return chunks, embeddings


async def get_memory_service(db: AsyncSession) -> MemoryService:
    return MemoryService(db)