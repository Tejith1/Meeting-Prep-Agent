"""
Phase 3: Database Schema

Models for commitment tracking. These integrate with Phase 1-2 database setup.
"""

from datetime import datetime, date
from enum import Enum
from typing import Optional, List, Any
from sqlalchemy import (
    Column, String, Integer, DateTime, Date, Boolean, Text,
    Float, ForeignKey, Table, JSON, Enum as SAEnum
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import declarative_base, relationship
import uuid

Base = declarative_base()


class CommitmentStatus(str, Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    MISSED = "missed"
    CHANGED = "changed"


class CommitmentRole(str, Enum):
    PROACTIVE = "proactive"  # "I should do X"
    REACTIVE = "reactive"    # "You should do Y"
    ACKNOWLEDGMENT = "acknowledgment"  # "I understand I need to do X"


class CommitmentSource(Base):
    """Traceability back to the source of a commitment."""

    __tablename__ = "commitment_sources"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    commitment_id = Column(String, ForeignKey("commitments.id"), nullable=False)
    source_id = Column(String, nullable=False)  # meeting_id, email_id, etc.
    source_type = Column(String, nullable=False)  # meeting, email, manual
    transcript_segment = Column(Text, nullable=True)
    confidence = Column(Float, default=1.0)
    extracted_at = Column(DateTime, default=datetime.utcnow)

    commitment = relationship("Commitment", back_populates="source_obj")


class Commitment(Base):
    """A commitment extracted from a meeting or interaction."""

    __tablename__ = "commitments"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    contact_id = Column(String, ForeignKey("contacts.id"), nullable=False)

    # Commitment details
    description = Column(Text, nullable=False)
    role = Column(SAEnum(CommitmentRole), default=CommitmentRole.PROACTIVE)
    owner_is_me = Column(Boolean, default=True)
    deadline = Column(Date, nullable=True)
    status = Column(SAEnum(CommitmentStatus), default=CommitmentStatus.ACTIVE)

    # Metadata
    priority = Column(Integer, default=3)
    category = Column(String, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    source_obj = relationship("CommitmentSource", back_populates="commitment", uselist=False)

    # For duplicate detection and change tracking
    related_commitment_ids = Column(JSON, default=list)


class CommitmentChange(Base):
    """Track when a commitment is modified."""

    __tablename__ = "commitment_changes"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    original_commitment_id = Column(String, nullable=False)
    change_type = Column(String, nullable=False)  # "deadline_extended", "task_modified", "cancelled"
    previous_value = Column(JSON, nullable=True)
    new_value = Column(JSON, nullable=True)
    changed_at = Column(DateTime, default=datetime.utcnow)
    changed_by = Column(String, nullable=False)  # contact_id or "user"


class CommitmentNotification(Base):
    """Record of notifications sent about commitments."""

    __tablename__ = "commitment_notifications"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    commitment_id = Column(String, ForeignKey("commitments.id"), nullable=False)
    notification_type = Column(String, nullable=False)  # "due_soon", "missed", "new_commitment"
    message = Column(Text, nullable=False)
    sent_at = Column(DateTime, default=datetime.utcnow)
    channel = Column(String, default="email")  # email, push, in_app

    commitment = relationship("Commitment", backref="notifications")


# Association table for commitment meeting membership (many-to-many)
commitment_meeting = Table(
    "commitment_meeting",
    Base.metadata,
    Column("commitment_id", String, ForeignKey("commitments.id"), primary_key=True),
    Column("meeting_id", String, primary_key=True)
)


# SQLAlchemy-style Pydantic models for FastAPI
class CommitmentCreate(BaseModel):
    description: str
    contact_id: str
    role: CommitmentRole = CommitmentRole.PROACTIVE
    deadline: Optional[date] = None
    priority: int = 3
    category: Optional[str] = None
    meeting_id: Optional[str] = None


class CommitmentRead(BaseModel):
    id: str
    contact_id: str
    description: str
    role: CommitmentRole
    deadline: Optional[date]
    status: CommitmentStatus
    priority: int
    category: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True


class CommitmentMonitor(BaseModel):
    contact_id: Optional[str]
    open_commitments: List[CommitmentRead]
    upcoming_deadlines: List[CommitmentRead]
    overdue_commitments: List[CommitmentRead]
    recent_completions: List[CommitmentRead]
    summary: dict