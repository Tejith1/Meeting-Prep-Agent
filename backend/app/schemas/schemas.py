from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, EmailStr, Field, validator
from uuid import UUID
from enum import Enum


class MeetingStatus(str, Enum):
    DRAFT = "draft"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class TranscriptStatus(str, Enum):
    UPLOADED = "uploaded"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    FAILED = "failed"


class ContactBase(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=255)
    email: Optional[EmailStr] = None
    company: Optional[str] = Field(None, max_length=255)
    job_title: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    notes: Optional[str] = None


class ContactCreate(ContactBase):
    pass


class ContactUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=1, max_length=255)
    email: Optional[EmailStr] = None
    company: Optional[str] = Field(None, max_length=255)
    job_title: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    notes: Optional[str] = None


class ContactResponse(ContactBase):
    id: UUID
    user_id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MeetingBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    meeting_date: datetime
    meeting_type: Optional[str] = Field(None, max_length=100)


class MeetingCreate(MeetingBase):
    participant_ids: List[UUID] = []


class MeetingUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = None
    meeting_date: Optional[datetime] = None
    meeting_type: Optional[str] = Field(None, max_length=100)
    participant_ids: Optional[List[UUID]] = None


class MeetingResponse(MeetingBase):
    id: UUID
    user_id: UUID
    status: MeetingStatus
    transcript_id: Optional[UUID] = None
    summary_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MeetingDetailResponse(MeetingResponse):
    participants: List[ContactResponse] = []


class TranscriptResponse(BaseModel):
    id: UUID
    meeting_id: UUID
    user_id: UUID
    filename: str
    file_type: str
    file_size: Optional[int] = None
    status: TranscriptStatus
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TranscriptTextResponse(BaseModel):
    transcript_id: UUID
    raw_text: Optional[str] = None


class MeetingSummaryBase(BaseModel):
    overview: Optional[str] = None
    detailed_summary: Optional[str] = None
    topics: List[Dict[str, Any]] = []
    decisions: List[str] = []
    unresolved_questions: List[str] = []
    key_takeaways: List[str] = []
    participants_mentioned: List[str] = []


class MeetingSummaryCreate(MeetingSummaryBase):
    meeting_id: UUID


class MeetingSummaryResponse(MeetingSummaryBase):
    id: UUID
    meeting_id: UUID
    user_id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MemoryChunkResponse(BaseModel):
    id: UUID
    user_id: UUID
    meeting_id: UUID
    contact_id: Optional[UUID] = None
    chunk_text: str
    source_type: str
    source_reference: Optional[str] = None
    meeting_date: datetime
    chunk_sequence: int
    created_at: datetime

    class Config:
        from_attributes = True


class MemorySearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    contact_id: Optional[UUID] = None
    meeting_id: Optional[UUID] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    limit: int = Field(10, ge=1, le=50)
    similarity_threshold: float = Field(0.7, ge=0.0, le=1.0)


class MemorySearchResult(BaseModel):
    chunk: MemoryChunkResponse
    similarity: float


class ContactTimelineResponse(BaseModel):
    contact: ContactResponse
    meetings: List[MeetingResponse]
    total_meetings: int


class SummarizeRequest(BaseModel):
    transcript_text: str = Field(..., min_length=10)
    meeting_title: Optional[str] = None


class SummaryTopic(BaseModel):
    title: str
    description: str


class StructuredSummary(BaseModel):
    overview: Optional[str] = None
    detailed_summary: Optional[str] = None
    topics: List[SummaryTopic] = []
    decisions: List[str] = []
    unresolved_questions: List[str] = []
    key_takeaways: List[str] = []
    participants_mentioned: List[str] = []


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    contact_id: Optional[UUID] = None
    conversation_id: Optional[UUID] = None


class SourceReference(BaseModel):
    meeting_id: UUID
    meeting_title: str
    meeting_date: datetime
    contact_name: Optional[str] = None
    excerpt: str
    chunk_id: UUID


class ChatResponse(BaseModel):
    response: str
    sources: List[SourceReference] = []
    conversation_id: UUID


class ConversationSessionResponse(BaseModel):
    id: UUID
    user_id: UUID
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ConversationMessageResponse(BaseModel):
    id: UUID
    session_id: UUID
    role: str
    content: str
    sources: List[SourceReference] = []
    created_at: datetime

    class Config:
        from_attributes = True


class ConversationDetailResponse(ConversationSessionResponse):
    messages: List[ConversationMessageResponse] = []


class DashboardStats(BaseModel):
    total_contacts: int
    total_meetings: int
    recent_meetings: List[MeetingResponse]
    recent_summaries: List[MeetingSummaryResponse]


class ErrorResponse(BaseModel):
    detail: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: Optional[UUID] = None