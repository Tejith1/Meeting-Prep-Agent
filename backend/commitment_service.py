"""
Phase 3: Commitment Service

Core business logic for commitment tracking and monitoring.
Integrates with Gemini to extract commitments from transcripts.
"""

from datetime import datetime, date, timedelta
from typing import List, Optional, Protocol, Dict, Any
from enum import Enum
import re
import uuid

from backend.commitment_models import (
    Commitment, CommitmentRole, CommitmentStatus,
    CommitmentSource, CommitmentChange, CommitmentMonitor,
    CommitmentNotification, CommitmentExtractRequest
)


class CommitmentStorage(Protocol):
    """Persistence layer - to be implemented with PostgreSQL."""

    def save_commitment(self, commitment: Commitment) -> Commitment:
        ...

    def get_commitment(self, commitment_id: str) -> Optional[Commitment]:
        ...

    def find_commitments_by_contact(self, contact_id: str) -> List[Commitment]:
        ...

    def find_commitments_by_status(self, status: CommitmentStatus) -> List[Commitment]:
        ...

    def update_commitment(self, commitment: Commitment) -> Commitment:
        ...

    def delete_commitment(self, commitment_id: str) -> bool:
        ...

    def find_overdue_commitments(self) -> List[Commitment]:
        ...

    def find_commitments_due_before(self, target_date: date) -> List[Commitment]:
        ...


class GeminiClient(Protocol):
    """Gemini AI client for commitment extraction - to be implemented with actual API."""

    def extract_commitments(self, text: str, context: Dict[str, Any]) -> List[Dict]:
        ...


# In-memory storage for development/stub
class InMemoryCommitmentStorage:
    def __init__(self):
        self._commitments: Dict[str, Commitment] = {}

    def save_commitment(self, commitment: Commitment) -> Commitment:
        if commitment.id not in self._commitments:
            self._commitments[commitment.id] = commitment
        else:
            self._commitments[commitment.id] = commitment
        return commitment

    def get_commitment(self, commitment_id: str) -> Optional[Commitment]:
        return self._commitments.get(commitment_id)

    def find_commitments_by_contact(self, contact_id: str) -> List[Commitment]:
        return [c for c in self._commitments.values()
                if c.contact_id == contact_id and c.status == CommitmentStatus.ACTIVE]

    def find_commitments_by_status(self, status: CommitmentStatus) -> List[Commitment]:
        return [c for c in self._commitments.values() if c.status == status]

    def update_commitment(self, commitment: Commitment) -> Commitment:
        commitment.last_updated = datetime.utcnow()
        self._commitments[commitment.id] = commitment
        return commitment

    def delete_commitment(self, commitment_id: str) -> bool:
        if commitment_id in self._commitments:
            del self._commitments[commitment_id]
            return True
        return False

    def find_overdue_commitments(self) -> List[Commitment]:
        today = date.today()
        return [c for c in self._commitments.values()
                if c.status == CommitmentStatus.ACTIVE
                and c.deadline
                and c.deadline < today]

    def find_commitments_due_before(self, target_date: date) -> List[Commitment]:
        return [c for c in self._commitments.values()
                if c.status == CommitmentStatus.ACTIVE
                and c.deadline
                and c.deadline <= target_date]


class PatternBasedExtractor:
    """
    Rule-based commitment extraction as fallback/backup.
    Uses regex patterns to identify commitment statements.
    """

    # Patterns for common commitment phrases
    COMMITMENT_PATTERNS = [
        r'\b(I|we) (?:should|must|will|need to|agree to|promise to)\s+([^.,;!?]+)',
        r'\b(you|we) (?:should|must|will|need to|please)\s+([^.,;!?]+)',
        r'\b(I|we) will (?:get back to you|follow up|send|provide|schedule)\s+([^.,;!?]+)',
        r'\b(Please|please)\s+([^.,;!?]+)\b',
        r'\b(Can|Can you|Can we)\s+([^.,;!?]+)\b',
    ]

    ROLE_PATTERNS = {
        'proactive': [
            (r'\b(I need to|I should|I will)\b', CommitmentRole.PROACTIVE),
            (r'\b(We should|Let\'?s|We\'?ll)\b', CommitmentRole.PROACTIVE),
        ],
        'reactive': [
            (r'\b(You should|You\'?ll|You need to|Please)\b', CommitmentRole.REACTIVE),
            (r'\b(I understand)\b', CommitmentRole.ACKNOWLEDGMENT),
        ]
    }

    def extract_from_text(self, text: str, contact_id: str, meeting_id: Optional[str] = None) -> List[dict]:
        """Extract potential commitments from text using patterns."""
        commitments = []

        for pattern in self.COMMITMENT_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                # Determine role
                role = CommitmentRole.PROACTIVE
                for role_pattern, role_value in self.ROLE_PATTERNS.get('proactive', []):
                    if re.search(role_pattern, text, re.IGNORECASE):
                        role = role_value
                        break
                for role_pattern, role_value in self.ROLE_PATTERNS.get('reactive', []):
                    if re.search(role_pattern, text, re.IGNORECASE):
                        role = role_value
                        break

                description = match.group(0).strip()
                if len(description) > 50:
                    description = description[:47] + "..."

                commitments.append({
                    'description': description,
                    'role': role,
                    'confidence': 0.7,  # Pattern-based has lower confidence
                    'evidence': match.group(0)[:100],
                    'source': {
                        'source_id': meeting_id or 'manual',
                        'source_type': 'meeting' if meeting_id else 'manual'
                    }
                })

        return commitments


class CommitmentService:
    """
    Main service for commitment tracking.
    Coordinates extraction, storage, monitoring, and notifications.
    """

    def __init__(
        self,
        storage: CommitmentStorage,
        gemini: Optional[GeminiClient] = None,
        pattern_extractor: Optional[PatternBasedExtractor] = None
    ):
        self.storage = storage
        self.gemini = gemini
        self.pattern_extractor = pattern_extractor or PatternBasedExtractor()
        self._changes: List[CommitmentChange] = []

    def process_transcript(
        self,
        transcript_text: str,
        contact_id: str,
        meeting_id: Optional[str] = None,
        meeting_date: Optional[date] = None
    ) -> List[Commitment]:
        """
        Extract commitments from a transcript and save them.
        Returns list of created commitments.
        """
        created_commitments = []

        # Try Gemini first, fall back to pattern-based
        raw_commitments = []
        if self.gemini:
            try:
                raw_commitments = self.gemini.extract_commitments(
                    transcript_text,
                    {'contact_id': contact_id, 'meeting_id': meeting_id}
                )
            except Exception:
                pass

        if not raw_commitments:
            raw_commitments = self.pattern_extractor.extract_from_text(
                transcript_text,
                contact_id,
                meeting_id
            )

        for raw in raw_commitments:
            commitment = self._create_commitment_from_raw(
                raw, contact_id, meeting_id or f"meeting-{uuid.uuid4()}", meeting_date
            )
            if commitment:
                self.storage.save_commitment(commitment)
                created_commitments.append(commitment)

        return created_commitments

    def _create_commitment_from_raw(
        self,
        raw: dict,
        contact_id: str,
        meeting_id: str,
        meeting_date: Optional[date] = None
    ) -> Optional[Commitment]:
        """Create a Commitment object from extracted data."""
        source_data = raw.get('source', {})

        return Commitment(
            id=f"commit-{uuid.uuid4()}",
            contact_id=contact_id,
            description=raw.get('description', ''),
            role=raw.get('role', CommitmentRole.PROACTIVE),
            owner_is_me=raw.get('role', CommitmentRole.PROACTIVE) == CommitmentRole.PROACTIVE,
            deadline=raw.get('deadline', meeting_date),
            status=CommitmentStatus.ACTIVE,
            priority=raw.get('priority', 3),
            category=raw.get('category'),
            source=CommitmentSource(
                source_id=meeting_id,
                source_type=source_data.get('source_type', 'meeting'),
                transcript_segment=raw.get('evidence'),
                confidence=raw.get('confidence', 0.5)
            ),
            notes=raw.get('notes')
        )

    def mark_completed(self, commitment_id: str) -> bool:
        """Mark a commitment as completed."""
        commitment = self.storage.get_commitment(commitment_id)
        if commitment:
            commitment.status = CommitmentStatus.COMPLETED
            commitment.completed_at = datetime.utcnow()
            self.storage.update_commitment(commitment)
            return True
        return False

    def mark_missed(self, commitment_id: str) -> bool:
        """Mark a commitment as missed (past deadline)."""
        commitment = self.storage.get_commitment(commitment_id)
        if commitment:
            commitment.status = CommitmentStatus.MISSED
            self.storage.update_commitment(commitment)
            return True
        return False

    def mark_cancelled(self, commitment_id: str, reason: Optional[str] = None) -> bool:
        """Mark a commitment as cancelled."""
        commitment = self.storage.get_commitment(commitment_id)
        if commitment:
            commitment.status = CommitmentStatus.CANCELLED
            commitment.notes = (commitment.notes or '') + f'\nCancelled:{reason}'
            self.storage.update_commitment(commitment)
            return True
        return False

    def update_deadline(self, commitment_id: str, new_deadline: date) -> bool:
        """Update a commitment's deadline and record the change."""
        commitment = self.storage.get_commitment(commitment_id)
        if commitment:
            old_deadline = commitment.deadline
            commitment.deadline = new_deadline
            commitment.last_updated = datetime.utcnow()
            self.storage.update_commitment(commitment)

            # Record change
            self._changes.append(CommitmentChange(
                original_commitment_id=commitment_id,
                change_type='deadline_modified',
                previous_value=str(old_deadline) if old_deadline else None,
                new_value=str(new_deadline)
            ))
            return True
        return False

    def get_monitor(self, contact_id: Optional[str] = None) -> CommitmentMonitor:
        """Get a commitment overview for a contact or the whole user."""
        if contact_id:
            open_commitments = self.storage.find_commitments_by_contact(contact_id)
            overdue = self.storage.find_overdue_commitments()
            open_commitments = [c for c in open_commitments if c in overdue]
            open_commitments = [
                c for c in open_commitments
                if c.contact_id == contact_id and c.status == CommitmentStatus.ACTIVE
            ]
        else:
            open_commitments = [
                c for c in self.storage.find_commitments_by_status(CommitmentStatus.ACTIVE)
            ]

        today = date.today()
        week_from_now = today + timedelta(days=7)

        upcoming = [c for c in open_commitments if c.deadline and today < c.deadline <= week_from_now]
        overdue = [c for c in open_commitments if c.deadline and c.deadline < today]
        recent_completions = [
            c for c in self.storage.find_commitments_by_status(CommitmentStatus.COMPLETED)
            if c.completed_at and (datetime.utcnow() - c.completed_at).days <= 7
        ]

        return CommitmentMonitor(
            contact_id=contact_id,
            open_commitments=open_commitments,
            upcoming_deadlines=upcoming,
            overdue_commitments=overdue,
            recent_completions=recent_completions,
            summary={
                'total_open': len(open_commitments),
                'overdue_count': len(overdue),
                'upcoming_count': len(upcoming),
                'completion_rate': len(recent_completions) / max(len(recent_completions) + len(open_commitments), 1)
            }
        )

    def detect_duplicates(self, threshold: int = 2) -> List[tuple]:
        """Find potentially duplicate commitments with similar descriptions."""
        all_commitments = list(self.storage.find_commitments_by_status(CommitmentStatus.ACTIVE))
        duplicates = []

        for i, c1 in enumerate(all_commitments):
            for c2 in all_commitments[i+1:]:
                if abs(len(c1.description) - len(c2.description)) <= threshold:
                    if self._fuzzy_match(c1.description.lower(), c2.description.lower()):
                        duplicates.append((c1.id, c2.id))

        return duplicates

    def _fuzzy_match(self, s1: str, s2: str) -> bool:
        """Simple fuzzy matching for duplicate detection."""
        from difflib import SequenceMatcher
        return SequenceMatcher(None, s1, s2).ratio() > 0.85

    def get_upcoming_deadlines(self, days: int = 7) -> List[Commitment]:
        """Get commitments due within the next N days."""
        target_date = date.today() + timedelta(days=days)
        return self.storage.find_commitments_due_before(target_date)


# Global singleton storage (will be replaced by database storage)
_commitment_storage: Optional[CommitmentStorage] = None

def get_commitment_service() -> CommitmentService:
    global _commitment_storage
    if _commitment_storage is None:
        _commitment_storage = InMemoryCommitmentStorage()
    return CommitmentService(storage=_commitment_storage)


def set_commitment_storage(storage: CommitmentStorage):
    """Set the storage backend (e.g., for database integration later)."""
    global _commitment_storage
    _commitment_storage = storage