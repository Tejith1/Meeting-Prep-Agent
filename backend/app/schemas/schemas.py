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
    meeting_url: Optional[str] = None  # NEW: Meeting link/URL
    platform: Optional[str] = None  # NEW: MeetMind Room, Google Meet, Zoom, Teams
    timezone: Optional[str] = Field(None, max_length=100)  # NEW: Meeting timezone
    duration_minutes: Optional[int] = Field(None, ge=1, le=1440)  # NEW: Meeting duration in minutes


class MeetingCreate(MeetingBase):
    participant_ids: List[UUID] = []
    meeting_url: Optional[str] = None
    platform: Optional[str] = None
    timezone: Optional[str] = None
    duration_minutes: Optional[int] = None


class MeetingUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = None
    meeting_date: Optional[datetime] = None
    meeting_type: Optional[str] = Field(None, max_length=100)
    meeting_url: Optional[str] = None
    platform: Optional[str] = None
    participant_ids: Optional[List[UUID]] = None
    timezone: Optional[str] = None
    duration_minutes: Optional[int] = None


class MeetingResponse(MeetingBase):
    id: UUID
    user_id: UUID
    status: MeetingStatus
    transcript_id: Optional[UUID] = None
    summary_id: Optional[UUID] = None
    meeting_url: Optional[str] = None
    platform: Optional[str] = None
    timezone: Optional[str] = None
    duration_minutes: Optional[int] = None
    notified_contacts: List[Dict[str, Any]] = []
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


class TranscriptTextSubmit(BaseModel):
    raw_text: str = Field(..., min_length=1)
    filename: str = "pasted_transcript.txt"
    auto_process: bool = True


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


# ── Phase 5 & 6 Schemas ──


class ProcessingStatus(str, Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    AWAITING_REVIEW = "awaiting_review"
    COMPLETED = "completed"
    FAILED = "failed"


class DecisionResponse(BaseModel):
    id: UUID
    user_id: UUID
    meeting_id: UUID
    description: str
    source_reference: Optional[str] = None
    confidence: float
    review_status: str
    created_at: datetime

    class Config:
        from_attributes = True


class DecisionReview(BaseModel):
    review_status: str = Field(..., pattern="^(approved|edited|rejected)$")
    description: Optional[str] = None


class ActionItemCreate(BaseModel):
    meeting_id: UUID
    description: str = Field(..., min_length=1)
    contact_id: Optional[UUID] = None
    owner_id: Optional[UUID] = None
    commitment_id: Optional[UUID] = None
    deadline: Optional[datetime] = None
    priority: int = Field(3, ge=1, le=5)
    status: str = "pending"
    task_type: Optional[str] = "assigned"  # assigned | discussed | milestone
    category: Optional[str] = "other"
    estimated_minutes: Optional[int] = Field(None, ge=5, le=480)
    scheduled_date: Optional[str] = None
    source_reference: Optional[str] = None


class ActionItemResponse(BaseModel):
    id: UUID
    user_id: UUID
    meeting_id: UUID
    contact_id: Optional[UUID] = None
    commitment_id: Optional[UUID] = None
    description: str
    owner_id: Optional[UUID] = None
    deadline: Optional[datetime] = None
    priority: int
    status: str
    source_reference: Optional[str] = None
    task_type: str = "assigned"
    category: Optional[str] = None
    owner_name: Optional[str] = None
    meeting_title: Optional[str] = None
    meeting_date: Optional[datetime] = None
    source_excerpt: Optional[str] = None
    estimated_minutes: Optional[int] = None
    scheduled_date: Optional[str] = None
    progress_percent: int = 0
    is_overdue: bool = False
    is_carryover: bool = False
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ActionItemUpdate(BaseModel):
    description: Optional[str] = None
    owner_id: Optional[UUID] = None
    contact_id: Optional[UUID] = None
    deadline: Optional[datetime] = None
    priority: Optional[int] = Field(None, ge=1, le=5)
    status: Optional[str] = None
    task_type: Optional[str] = None
    category: Optional[str] = None
    estimated_minutes: Optional[int] = Field(None, ge=5, le=480)
    scheduled_date: Optional[str] = None
    source_excerpt: Optional[str] = None
    progress_note: Optional[str] = None


class CommitmentResponse(BaseModel):
    id: UUID
    user_id: UUID
    contact_id: Optional[UUID] = None
    meeting_id: Optional[UUID] = None
    description: str
    status: str
    deadline: Optional[datetime] = None
    owner_id: Optional[UUID] = None
    priority: int
    category: Optional[str] = None
    source_reference: Optional[str] = None
    confidence: float
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CommitmentEventResponse(BaseModel):
    id: UUID
    commitment_id: str
    event_type: str
    previous_value: Optional[Dict[str, Any]] = None
    new_value: Optional[Dict[str, Any]] = None
    source_meeting_id: Optional[UUID] = None
    source_reference: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class CommitmentHistoryResponse(BaseModel):
    commitment_id: UUID
    description: str
    events: List[CommitmentEventResponse]


class FollowUpDraftResponse(BaseModel):
    id: UUID
    user_id: UUID
    contact_id: Optional[UUID] = None
    meeting_id: Optional[UUID] = None
    subject: Optional[str] = None
    body: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class FollowUpDraftUpdate(BaseModel):
    subject: Optional[str] = None
    body: Optional[str] = None
    status: Optional[str] = None


class PreferenceResponse(BaseModel):
    id: UUID
    user_id: UUID
    preference_key: str
    preference_value: Dict[str, Any]
    source: str
    confidence: float
    user_verified: bool
    updated_at: datetime

    class Config:
        from_attributes = True


class PreferenceCreate(BaseModel):
    preference_key: str
    preference_value: Dict[str, Any]
    source: str = "manual"
    confidence: float = Field(1.0, ge=0.0, le=1.0)
    user_verified: bool = False


class PreferenceUpdate(BaseModel):
    preference_value: Optional[Dict[str, Any]] = None
    source: Optional[str] = None
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    user_verified: Optional[bool] = None


class AgendaItemResponse(BaseModel):
    id: UUID
    agenda_id: UUID
    description: str
    reason: Optional[str] = None
    source_reference: Optional[str] = None
    status: str
    order_index: int

    class Config:
        from_attributes = True


class AgendaResponse(BaseModel):
    id: UUID
    user_id: UUID
    meeting_id: UUID
    agenda_content: List[Dict[str, Any]]
    status: str
    created_at: datetime
    updated_at: datetime
    items: List[AgendaItemResponse] = []

    class Config:
        from_attributes = True


class AgendaGenerateRequest(BaseModel):
    meeting_id: UUID
    purpose: Optional[str] = None


class AgendaItemUpdate(BaseModel):
    description: Optional[str] = None
    reason: Optional[str] = None
    status: Optional[str] = None
    order_index: Optional[int] = None


class ProcessingJobResponse(BaseModel):
    id: UUID
    user_id: UUID
    meeting_id: UUID
    job_type: str
    status: str
    error_message: Optional[str] = None
    retry_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class MeetingProcessRequest(BaseModel):
    meeting_id: Optional[UUID] = None
    job_type: str = "full_pipeline"


class MeetingProcessResponse(BaseModel):
    job_id: UUID
    meeting_id: UUID
    stages: Dict[str, Any]
    overall_status: str


class MeetingGapAlert(BaseModel):
    topic: str
    reason: str
    source_meeting_id: UUID
    source_meeting_title: str
    source_meeting_date: datetime
    evidence: str
    suggested_action: str


class MeetingGapResponse(BaseModel):
    contact_id: UUID
    contact_name: str
    alerts: List[MeetingGapAlert]


class WeeklyReportResponse(BaseModel):
    id: UUID
    user_id: UUID
    period_start: datetime
    period_end: datetime
    report_content: Dict[str, Any]
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class ContactInsightResponse(BaseModel):
    id: UUID
    user_id: UUID
    contact_id: UUID
    insight_type: str
    insight_content: Dict[str, Any]
    source_reference: Optional[str] = None
    updated_at: datetime

    class Config:
        from_attributes = True


class VoiceTranscribeRequest(BaseModel):
    audio_file_path: str
    language: Optional[str] = "en"


class VoiceTranscribeResponse(BaseModel):
    transcript: str
    language: str
    duration_seconds: Optional[float] = None


class VoiceRespondRequest(BaseModel):
    message: str
    contact_id: Optional[UUID] = None
    conversation_id: Optional[UUID] = None


class VoiceRespondResponse(BaseModel):
    response: str
    sources: List[SourceReference] = []
    conversation_id: UUID


# Phase 4: Preparation Briefing Schema


class PreparationBriefing(BaseModel):
    meeting_id: UUID
    meeting_title: str
    meeting_date: datetime
    participants: List[ContactResponse] = []
    open_commitments: List[CommitmentResponse] = []
    key_facts: List[Dict[str, Any]] = []
    action_items: List[str] = []

    class Config:
        from_attributes = True