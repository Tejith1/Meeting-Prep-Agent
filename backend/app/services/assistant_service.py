from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
import uuid
import json

from app.models.models import (
    ConversationSession, ConversationMessage, Meeting, Contact, MemoryChunk, MeetingParticipant
)
from app.services.retrieval_service import RetrievalService
from app.services.gemini_service import gemini_service
from app.schemas.schemas import SourceReference, StructuredSummary


class AssistantService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.retrieval = RetrievalService(db)

    def _build_context_prompt(
        self,
        question: str,
        retrieved_chunks: List,
        contact: Optional[Contact] = None
    ) -> str:
        contact_context = f"Contact: {contact.full_name}" if contact else "All contacts"

        context_parts = []
        for i, result in enumerate(retrieved_chunks):
            chunk = result.chunk
            similarity = result.similarity
            context_parts.append(
                f"[Source {i+1}] (Similarity: {similarity:.2f})\n"
                f"Meeting Date: {chunk.meeting_date.strftime('%Y-%m-%d')}\n"
                f"Source: {chunk.source_type}\n"
                f"Content: {chunk.chunk_text}\n"
            )

        context = "\n".join(context_parts) if context_parts else "No relevant memory found."

        return f"""You are MeetMind, an AI meeting intelligence assistant. Answer the user's question based ONLY on the provided memory context.

{contact_context}

USER QUESTION: {question}

RELEVANT MEMORY CONTEXT:
{context}

INSTRUCTIONS:
- Answer ONLY using the provided memory context
- If the context doesn't contain enough information, explicitly say so
- Do not invent or infer information not present in the context
- Distinguish between what was directly stated vs. what you interpret
- Cite sources using [Source X] format for each factual claim
- If information is uncertain, use language like "appears to", "mentioned", "discussed"
- Be concise but complete

RESPONSE FORMAT:
Provide a clear answer with source citations. End with a brief summary of what information was found vs. what was not found."""

    async def chat(
        self,
        user_id: UUID,
        message: str,
        contact_id: Optional[UUID] = None,
        conversation_id: Optional[UUID] = None
    ) -> tuple[str, List[SourceReference], UUID]:
        # Get or create conversation session
        if conversation_id:
            session_result = await self.db.execute(
                select(ConversationSession).where(
                    and_(ConversationSession.id == conversation_id, ConversationSession.user_id == user_id)
                )
            )
            session = session_result.scalar_one_or_none()
        else:
            session = None

        if not session:
            session = ConversationSession(
                id=uuid.uuid4(),
                user_id=user_id,
                title=message[:50] + "..." if len(message) > 50 else message,
            )
            self.db.add(session)
            await self.db.flush()

        # Get contact if specified
        contact = None
        if contact_id:
            contact_result = await self.db.execute(
                select(Contact).where(and_(Contact.id == contact_id, Contact.user_id == user_id))
            )
            contact = contact_result.scalar_one_or_none()

        # Retrieve relevant memory
        retrieved = await self.retrieval.search_memory(
            query=message,
            user_id=user_id,
            contact_id=contact_id,
            limit=10,
            similarity_threshold=0.6
        )

        # Build prompt and get AI response
        prompt = self._build_context_prompt(message, retrieved, contact)

        try:
            response = await gemini_service.model.generate_content_async(
                prompt,
                generation_config=genai.GenerationConfig(
                    temperature=0.3,
                )
            )
            ai_response = response.text
        except Exception as e:
            ai_response = f"I encountered an error generating a response: {str(e)}"

        # Build source references
        sources = []
        for result in retrieved:
            chunk = result.chunk
            # Get meeting info for source reference
            meeting_result = await self.db.execute(
                select(Meeting).where(Meeting.id == chunk.meeting_id)
            )
            meeting = meeting_result.scalar_one_or_none()
            if meeting:
                contact_name = None
                if chunk.contact_id:
                    contact_result = await self.db.execute(
                        select(Contact).where(Contact.id == chunk.contact_id)
                    )
                    contact_obj = contact_result.scalar_one_or_none()
                    if contact_obj:
                        contact_name = contact_obj.full_name

                sources.append(SourceReference(
                    meeting_id=meeting.id,
                    meeting_title=meeting.title,
                    meeting_date=meeting.meeting_date,
                    contact_name=contact_name,
                    excerpt=chunk.chunk_text[:300] + "..." if len(chunk.chunk_text) > 300 else chunk.chunk_text,
                    chunk_id=chunk.id,
                ))

        # Save user message
        user_msg = ConversationMessage(
            id=uuid.uuid4(),
            session_id=session.id,
            role="user",
            content=message,
            sources=[],
        )
        self.db.add(user_msg)

        # Save assistant message
        asst_msg = ConversationMessage(
            id=uuid.uuid4(),
            session_id=session.id,
            role="assistant",
            content=ai_response,
            sources=[s.model_dump() for s in sources],
        )
        self.db.add(asst_msg)

        session.updated_at = datetime.utcnow()
        await self.db.commit()

        return ai_response, sources, session.id


async def get_assistant_service(db: AsyncSession) -> AssistantService:
    return AssistantService(db)