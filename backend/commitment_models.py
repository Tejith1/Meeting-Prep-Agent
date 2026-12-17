"""
Phase 3: Commitment Intelligence Models

Models and schemas for tracking promises, deadlines, and follow-ups.
"""

from datetime import datetime, date
from enum import Enum
from typing import Optional, List, Callable, Any
from pydantic import BaseModel, Field


class CommitmentRole(str, Enum):
    PROACTIVE = "proactive"  # "I should do X"
    REACTIVE = "reactive"    # "You should do Y"
    ACKNOWLEDGMENT = "acknowledgment"  # "I understand I need to do X"


class CommitmentStatus(str, Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    MISSED = "missed"
    CHANGED = "changed"  # Deadline or task modified


class CommitmentSource(BaseModel):
    """Traceability back to the source of a commitment."""
    source_id: str  # meeting_id, email_id, etc.
    source_type: str  # meeting, email, manual
    transcript_segment: Optional[str] = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    extracted_at: datetime = Field(default_factory=datetime.utcnow)


class Commitment(BaseModel):
    """
    A commitment extracted from a meeting or interaction.
    Tracks what was promised, by whom, and when.
    """
    id: str
    contact_id: str
    description: str  # What was committed to
    role: CommitmentRole  # Who is responsible (proposer)
    owner_is_me: bool  # True if "I" made this commitment
    deadline: Optional[date] = None
    status: CommitmentStatus = CommitmentStatus.ACTIVE
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    priority: int = 1  # 1-5 scale
    category: Optional[str] = None  # e.g., "task", "information", "decision"

    # Traceability
    source: CommitmentSource
    related_commitment_ids: List[str] = []  # For duplicates, changes, etc.

    # Metadata
    last_updated: datetime = Field(default_factory=datetime.utcnow)
    notes: Optional[str] = None


class CommitmentChange(BaseModel):
    """Track when a commitment is modified."""
    original_commitment_id: str
    change_type: str  # "deadline_extended", "task_modified", "cancelled"
    previous_value: Optional[Any] = None
    new_value: Optional[Any] = None
    changed_at: datetime = Field(default_factory=datetime.utcnow)
    changed_by: str = "user"  # contact_id or "user"


class CommitmentExtractRequest(BaseModel):
    """Request to extract commitments from a transcript."""
    transcript_text: str
    contact_id: str
    meeting_id: Optional[str] = None
    meeting_date: Optional[date] = None


class CommitmentExtractResult(BaseModel):
    """Result of commitment extraction."""
    commitments: List[dict]  # Raw extracted commitments
    confidence_scores: List[float]
    warnings: List[str] = []


class CommitmentMonitor(BaseModel):
    """Aggregated view of commitments for a contact or user."""
    contact_id: Optional[str] = None
    open_commitments: List[Commitment]
    upcoming_deadlines: List[Commitment]  # Within next 7 days
    overdue_commitments: List[Commitment]  # Past deadline
    recent_completions: List[Commitment]  # Last 7 days
    summary: dict  # Counts by status, priority, etc.


class CommitmentNotification(BaseModel):
    """Notification about a commitment."""
    commitment_id: str
    notification_type: str  # "due_soon", "missed", "new_commitment"
    message: str
    sent_at: datetime = Field(default_factory=datetime.utcnow)
    channel: str  # "email", "push", "in_app"