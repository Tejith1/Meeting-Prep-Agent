from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, ConversationSession, ConversationMessage, Contact, Meeting
from app.schemas.schemas import (
    ChatRequest, ChatResponse, ConversationSessionResponse, ConversationMessageResponse,
    ConversationDetailResponse, SourceReference
)
from app.services.assistant_service import AssistantService

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    assistant = AssistantService(db)
    response_text, sources, conversation_id = await assistant.chat(
        user_id=current_user.id,
        message=request.message,
        contact_id=request.contact_id,
        conversation_id=request.conversation_id,
    )
    return ChatResponse(
        response=response_text,
        sources=sources,
        conversation_id=conversation_id,
    )


@router.get("/conversations", response_model=List[ConversationSessionResponse])
async def list_conversations(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(ConversationSession)
        .where(ConversationSession.user_id == current_user.id)
        .order_by(ConversationSession.updated_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return result.scalars().all()


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(ConversationSession)
        .where(and_(ConversationSession.id == conversation_id, ConversationSession.user_id == current_user.id))
        .options(selectinload(ConversationSession.messages))
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return session


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(ConversationSession).where(
            and_(ConversationSession.id == conversation_id, ConversationSession.user_id == current_user.id)
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Conversation not found")

    await db.delete(session)
    await db.commit()