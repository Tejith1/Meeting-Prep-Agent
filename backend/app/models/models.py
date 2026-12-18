from datetime import datetime
from typing import Optional, List
from sqlalchemy import (
    Column, String, Text, DateTime, ForeignKey, Integer, Float, Enum as SAEnum,
    Index, UniqueConstraint, JSON, Boolean, Uuid as UUID
)
from sqlalchemy.orm import relationship, declarative_base
import uuid
import enum

Base = declarative_base()


class UserRole(str, enum.Enum):
    USER = "user"
    ADMIN = "admin"


class MeetingStatus(str, enum.Enum):
    DRAFT = "draft"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class TranscriptStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    FAILED = "failed"


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(255))
    avatar_url = Column(Text)
    role = Column(SAEnum(UserRole), default=UserRole.USER)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    contacts = relationship("Contact", back_populates="user", cascade="all, delete-orphan")
    meetings = relationship("Meeting", back_populates="user", cascade="all, delete-orphan")
    conversations = relationship("ConversationSession", back_populates="user", cascade="all, delete-orphan")


class Contact(Base):
    __tablename__ = "contacts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    full_name = Column(String(255), nullable=False)
    email = Column(String(255), index=True)
    company = Column(String(255))
    job_title = Column(String(255))
    phone = Column(String(50))
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="contacts")
    meetings = relationship("MeetingParticipant", back_populates="contact")
    memory_chunks = relationship("MemoryChunk", back_populates="contact")

    __table_args__ = (
        Index("ix_contacts_user_email", "user_id", "email"),
        UniqueConstraint("user_id", "email", name="uq_user_email"),
    )


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    description = Column(Text)
    meeting_date = Column(DateTime, nullable=False, index=True)
    meeting_type = Column(String(100))
    status = Column(SAEnum(MeetingStatus), default=MeetingStatus.DRAFT, nullable=False)
    meeting_url = Column(String(500), nullable=True)  # NEW: Meeting link/URL
    platform = Column(String(100), nullable=True)  # NEW: MeetMind Room, Google Meet, Zoom, Teams
    provider_meeting_id = Column(String(500), nullable=True)  # NEW: External provider meeting ID
    timezone = Column(String(100), nullable=True)  # NEW: Meeting timezone
    duration_minutes = Column(Integer, nullable=True)  # NEW: Meeting duration in minutes
    transcript_id = Column(UUID(as_uuid=True), ForeignKey("transcripts.id", ondelete="SET NULL"))
    summary_id = Column(UUID(as_uuid=True), ForeignKey("meeting_summaries.id", ondelete="SET NULL"))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="meetings")
    participants = relationship("MeetingParticipant", back_populates="meeting", cascade="all, delete-orphan")
    transcript = relationship("Transcript", back_populates="meeting", foreign_keys="Transcript.meeting_id", uselist=False)
    summary = relationship("MeetingSummary", back_populates="meeting", foreign_keys="MeetingSummary.meeting_id", uselist=False)
    memory_chunks = relationship("MemoryChunk", back_populates="meeting")


class MeetingParticipant(Base):
    __tablename__ = "meeting_participants"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False)
    contact_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(50), default="participant")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    meeting = relationship("Meeting", back_populates="participants")
    contact = relationship("Contact", back_populates="meetings")

    __table_args__ = (
        UniqueConstraint("meeting_id", "contact_id", name="uq_meeting_contact"),
    )


class Transcript(Base):
    __tablename__ = "transcripts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, unique=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(500), nullable=False)
    file_type = Column(String(50), nullable=False)
    file_size = Column(Integer)
    storage_path = Column(String(1000))
    raw_text = Column(Text)
    status = Column(SAEnum(TranscriptStatus), default=TranscriptStatus.UPLOADED, nullable=False)
    error_message = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    meeting = relationship("Meeting", back_populates="transcript", foreign_keys=[meeting_id])


class MeetingSummary(Base):
    __tablename__ = "meeting_summaries"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, unique=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    overview = Column(Text)
    detailed_summary = Column(Text)
    topics = Column(JSON, default=list)
    decisions = Column(JSON, default=list)
    unresolved_questions = Column(JSON, default=list)
    key_takeaways = Column(JSON, default=list)
    participants_mentioned = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    meeting = relationship("Meeting", back_populates="summary", foreign_keys=[meeting_id])


class MemoryChunk(Base):
    __tablename__ = "memory_chunks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True)
    chunk_text = Column(Text, nullable=False)
    source_type = Column(String(50), nullable=False)
    source_reference = Column(String(500))
    meeting_date = Column(DateTime, nullable=False, index=True)
    chunk_sequence = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    meeting = relationship("Meeting", back_populates="memory_chunks")
    contact = relationship("Contact", back_populates="memory_chunks")
    embedding = relationship("MemoryEmbedding", back_populates="chunk", uselist=False, cascade="all, delete-orphan")


class MemoryEmbedding(Base):
    __tablename__ = "memory_embeddings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    chunk_id = Column(UUID(as_uuid=True), ForeignKey("memory_chunks.id", ondelete="CASCADE"), nullable=False, unique=True)
    embedding = Column(JSON, nullable=False)
    model_name = Column(String(100), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    chunk = relationship("MemoryChunk", back_populates="embedding")


class ConversationSession(Base):
    __tablename__ = "conversation_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="conversations")
    messages = relationship("ConversationMessage", back_populates="session", cascade="all, delete-orphan")


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("conversation_sessions.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    sources = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    session = relationship("ConversationSession", back_populates="messages")


# ── Phase 5 & 6 Models ──


class MeetingProcessingJob(Base):
    """Tracks post-meeting processing pipeline status."""

    __tablename__ = "meeting_processing_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True)
    job_type = Column(String(50), nullable=False)
    status = Column(String(30), nullable=False, default="uploaded")  # uploaded, processing, awaiting_review, completed, failed
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    user = relationship("User")
    meeting = relationship("Meeting")


class Decision(Base):
    """A decision extracted from a meeting transcript."""

    __tablename__ = "decisions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True)
    description = Column(Text, nullable=False)
    source_reference = Column(String(500), nullable=True)
    confidence = Column(Float, default=0.5)
    review_status = Column(String(30), default="pending")  # pending, approved, edited, rejected
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User")
    meeting = relationship("Meeting")


class ActionItem(Base):
    """An action item extracted from a meeting."""

    __tablename__ = "action_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True)
    commitment_id = Column(UUID(as_uuid=True), ForeignKey("commitments.id", ondelete="SET NULL"), nullable=True, index=True)
    description = Column(Text, nullable=False)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True)
    deadline = Column(DateTime, nullable=True)
    priority = Column(Integer, default=3)
    status = Column(String(30), default="pending")  # pending, in_progress, completed, cancelled, overdue
    source_reference = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User")
    meeting = relationship("Meeting")
    contact = relationship("Contact", foreign_keys=[contact_id])
    owner = relationship("Contact", foreign_keys=[owner_id])


class Commitment(Base):
    """A commitment extracted from a meeting (Phase 5 extension)."""

    __tablename__ = "commitments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True)
    meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True, index=True)
    description = Column(Text, nullable=False)
    status = Column(String(30), default="active")  # active, completed, cancelled, missed
    deadline = Column(DateTime, nullable=True)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True)
    priority = Column(Integer, default=3)
    category = Column(String(100), nullable=True)
    source_reference = Column(String(500), nullable=True)
    confidence = Column(Float, default=0.5)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    user = relationship("User")
    contact = relationship("Contact", foreign_keys=[contact_id])
    owner = relationship("Contact", foreign_keys=[owner_id])
    meeting = relationship("Meeting")
    events = relationship(
        "CommitmentEvent",
        primaryjoin="cast(Commitment.id, String) == foreign(CommitmentEvent.commitment_id)",
        back_populates="commitment",
        viewonly=True,
    )


class CommitmentEvent(Base):
    """Records changes to a commitment for audit/history."""

    __tablename__ = "commitment_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    commitment_id = Column(String(36), nullable=False, index=True)  # stored as text for flexibility
    event_type = Column(String(50), nullable=False)  # deadline_changed, owner_changed, completed, superseded, contradictory
    previous_value = Column(JSON, nullable=True)
    new_value = Column(JSON, nullable=True)
    source_meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True)
    source_reference = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    meeting = relationship("Meeting")
    commitment = relationship(
        "Commitment",
        primaryjoin="cast(Commitment.id, String) == foreign(CommitmentEvent.commitment_id)",
        back_populates="events",
        viewonly=True,
    )


class FollowUpDraft(Base):
    """A draft follow-up email awaiting user approval."""

    __tablename__ = "followup_drafts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="CASCADE"), nullable=True, index=True)
    meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id", ondelete="CASCADE"), nullable=True, index=True)
    subject = Column(String(500), nullable=True)
    body = Column(Text, nullable=True)
    status = Column(String(30), default="draft")  # draft, edited, approved, sent, cancelled
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User")
    contact = relationship("Contact")
    meeting = relationship("Meeting")


class UserMeetingPreference(Base):
    """Learned or configured meeting preferences for a user."""

    __tablename__ = "user_meeting_preferences"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    preference_key = Column(String(100), nullable=False)
    preference_value = Column(JSON, nullable=False)
    source = Column(String(50), default="manual")  # manual, learned
    confidence = Column(Float, default=1.0)
    user_verified = Column(Boolean, default=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "preference_key", name="uq_user_preference_key"),
    )

    user = relationship("User")


class MeetingAgenda(Base):
    """A generated meeting agenda."""

    __tablename__ = "meeting_agendas"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True)
    agenda_content = Column(JSON, default=list)
    status = Column(String(30), default="draft")  # draft, finalized, completed
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User")
    meeting = relationship("Meeting")


class MeetingAgendaItem(Base):
    """An individual item within a meeting agenda."""

    __tablename__ = "meeting_agenda_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agenda_id = Column(UUID(as_uuid=True), ForeignKey("meeting_agendas.id", ondelete="CASCADE"), nullable=False)
    description = Column(Text, nullable=False)
    reason = Column(Text, nullable=True)
    source_reference = Column(String(500), nullable=True)
    status = Column(String(30), default="pending")  # pending, discussed, skipped
    order_index = Column(Integer, default=0)

    agenda = relationship("MeetingAgenda")


class WeeklyReport(Base):
    """A weekly meeting intelligence report."""

    __tablename__ = "weekly_reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    period_start = Column(DateTime, nullable=False)
    period_end = Column(DateTime, nullable=False)
    report_content = Column(JSON, nullable=False)
    status = Column(String(30), default="generated")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User")


class ContactInsight(Base):
    """AI-generated insight about a contact relationship."""

    __tablename__ = "contact_insights"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True)
    insight_type = Column(String(50), nullable=False)
    insight_content = Column(JSON, nullable=False)
    source_reference = Column(String(500), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "contact_id", "insight_type", name="uq_user_contact_insight_type"),
    )

    user = relationship("User")
    contact = relationship("Contact")