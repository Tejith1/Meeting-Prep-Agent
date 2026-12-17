"""
Phase 4: Automatic Meeting Preparation Service

Generates personalized briefings before meetings.
Integrates calendar, previous interactions, and commitments.
"""

from datetime import datetime, date, timedelta
from typing import List, Optional, Dict, Any, Protocol, TYPE_CHECKING
from dataclasses import dataclass, field
import uuid

from backend.commitment_models import Commitment, CommitmentStatus
from backend.commitment_service import CommitmentStorage
from backend.interfaces import ContactProfile, MeetingSummary, ContactInteraction


if TYPE_CHECKING:
    from typing_extensions import Protocol


class CalendarProtocol(Protocol):
    """Google Calendar integration protocol."""

    def get_upcoming_meetings(self, days: int = 7) -> List[Dict]:
        """Get upcoming meetings from Google Calendar."""
        ...

    def get_meeting_participants(self, meeting_id: str) -> List[Dict]:
        """Get participants for a meeting."""
        ...


class EmailProtocol(Protocol):
    """Email retrieval protocol (for Phase 4)."""

    def get_recent_emails(
        self,
        contact_id: Optional[str] = None,
        days: int = 7
    ) -> List[Dict]:
        """Get recent emails for a contact or all contacts."""
        ...


class ContactsProtocol(Protocol):
    """Contacts API protocol."""

    def get_contact(self, contact_id: str) -> Optional[ContactProfile]:
        ...

    def search_contacts(self, query: str) -> List[ContactProfile]:
        ...

    def create_contact(self, name: str, email: Optional[str] = None) -> ContactProfile:
        ...


class RetrievalProtocol(Protocol):
    """Retrieval API protocol."""

    def semantic_search(
        self,
        query: str,
        contact_id: Optional[str] = None,
        limit: int = 10,
        include_embeddings: bool = False
    ) -> List[ContactInteraction]:
        ...

    def get_interactions_by_contact(self, contact_id: str) -> List[ContactInteraction]:
        ...


@dataclass
class MeetingParticipant:
    """Participant in a meeting with their profile."""
    contact: ContactProfile
    role: str = "participant"  # organizer, required, optional
    relationship_notes: str = ""


@dataclass
class PreparationBriefing:
    """Complete briefing for a meeting."""
    meeting_id: str
    meeting_title: str
    meeting_date: datetime
    participants: List[MeetingParticipant] = field(default_factory=list)
    previous_interactions: List[ContactInteraction] = field(default_factory=list)
    open_commitments: List[Commitment] = field(default_factory=list)
    key_facts: List[Dict] = field(default_factory=list)
    recent_emails: List[Dict] = field(default_factory=list)
    action_items: List[str] = field(default_factory=list)
    generated_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "meeting_id": self.meeting_id,
            "meeting_title": self.meeting_title,
            "meeting_date": self.meeting_date.isoformat(),
            "generated_at": self.generated_at.isoformat(),
            "participants": [
                {
                    "contact": p.contact.model_dump() if hasattr(p.contact, 'model_dump') else str(p.contact),
                    "role": p.role,
                    "relationship_notes": p.relationship_notes
                }
                for p in self.participants
            ],
            "previous_interactions_count": len(self.previous_interactions),
            "open_commitments_count": len(self.open_commitments),
            "key_facts_count": len(self.key_facts),
            "action_items": self.action_items
        }


class PreparationService:
    """
    Service for generating meeting preparation briefings.
    Coordinates calendar, contacts, commitments, and interactions.
    """

    def __init__(
        self,
        calendar_service: Optional[CalendarProtocol] = None,
        email_service: Optional[EmailProtocol] = None,
        commitment_storage: Optional[CommitmentStorage] = None,
        contacts_api: Optional[ContactsProtocol] = None,
        retrieval_api: Optional[RetrievalProtocol] = None
    ):
        self.calendar = calendar_service
        self.email_service = email_service
        self.commitments = commitment_storage
        self.contacts_api = contacts_api
        self.retrieval_api = retrieval_api

    def generate_briefing(
        self,
        meeting_id: str,
        include_emails: bool = True,
        include_commitments: bool = True,
        include_context: bool = True,
        context_days: int = 30
    ) -> PreparationBriefing:
        """
        Generate a comprehensive briefing for a meeting.
        """
        # Get calendar details
        meeting_info = self._get_meeting_info(meeting_id) or {}
        title = meeting_info.get('title', 'Meeting')
        start_val = meeting_info.get('start', datetime.now())
        if isinstance(start_val, str):
            meeting_date = datetime.fromisoformat(start_val)
        else:
            meeting_date = start_val

        briefing = PreparationBriefing(
            meeting_id=meeting_id,
            meeting_title=title,
            meeting_date=meeting_date
        )

        # Get participants
        if self.calendar:
            participants = self._get_participants_for_meeting(meeting_id)
            briefing.participants = participants

            # Add context for each participant
            if include_context:
                for p in briefing.participants:
                    if p.contact.id:
                        interactions = self._get_context_for_contact(
                            p.contact.id, context_days
                        )
                        briefing.previous_interactions.extend(interactions)

        # Add commitments
        if include_commitments and self.commitments:
            all_participant_ids = [p.contact.id for p in briefing.participants]
            commitments = self._get_commitments_for_meeting(all_participant_ids)
            briefing.open_commitments = commitments

        # Add action items from open commitments
        briefing.action_items = [
            c.description
            for c in briefing.open_commitments
            if not c.owner_is_me  # Items user needs to follow up ON
        ]

        # Add key facts
        if self.retrieval_api:
            briefing.key_facts = self._extract_key_facts()

        # Add recent emails
        if include_emails:
            briefing.recent_emails = self._get_recent_emails(briefing.participants)

        return briefing

    def generate_upcoming_briefings(
        self,
        days: int = 3,
        pre_meeting_hours: int = 24
    ) -> List[PreparationBriefing]:
        """
        Generate briefings for all upcoming meetings.
        Used by scheduler (Phase 4) to prepare before meetings.
        """
        if not self.calendar:
            return []

        meetings = self.calendar.get_upcoming_meetings(days)
        briefings = []

        now = datetime.now()
        for meeting in meetings:
            start_val = meeting.get('start')
            if isinstance(start_val, str):
                start_time = datetime.fromisoformat(start_val)
            else:
                start_time = start_val
            if start_time and (start_time - now).total_seconds() > pre_meeting_hours * 3600:
                continue

            briefing = self.generate_briefing(meeting.get('id'))
            briefings.append(briefing)

        return briefings

    def _get_meeting_info(self, meeting_id: str) -> Optional[Dict]:
        """Get meeting details from calendar."""
        if not self.calendar:
            return None
        return self.calendar.get_meeting_participants(meeting_id)

    def _get_participants_for_meeting(self, meeting_id: str) -> List[MeetingParticipant]:
        """Get participants with their contact profiles."""
        if not self.calendar or not self.contacts_api:
            return []

        raw_participants = self.calendar.get_meeting_participants(meeting_id)
        participants = []

        for p in raw_participants:
            email = p.get('email') or p.get('participant_email')
            if email:
                # Look up or create contact
                contact = self._get_or_create_contact(email, p)
                if contact:
                    participants.append(MeetingParticipant(
                        contact=contact,
                        role=p.get('role', 'participant'),
                        relationship_notes=self._get_relationship_notes(contact, participants)
                    ))

        return participants

    def _get_or_create_contact(self, email: str, meeting_info: Dict) -> Optional[ContactProfile]:
        """Get existing contact or create stub based on email."""
        if self.contacts_api:
            # Try to find by email
            for contact in self.contacts_api.search_contacts(email):
                if contact.email == email:
                    return contact

            # Create stub if not found (will be completed when friend merges Phase 1)
            name = email.split('@')[0].replace('.', ' ').title()
            return self.contacts_api.create_contact(name, email)

        # Return minimal stub if API not available
        return ContactProfile(
            id=f"stub-{hash(email)}",
            name=name,
            email=email,
            relationship_level=0,
            open_commitments_count=0
        )

    def _get_connection_type(self, contact_id: str) -> str:
        """Determine how the user knows this contact."""
        if not self.retrieval_api or not contact_id:
            return "new"

        interactions = self.retrieval_api.get_interactions_by_contact(contact_id)
        if not interactions:
            return "new"

        if len(interactions) > 10:
            return "frequent"

        meeting_count = sum(1 for i in interactions if i.interaction_type == "meeting")
        if meeting_count >= 3:
            return "professional"

        return "acquaintance"

    def _get_relationship_notes(self, contact: ContactProfile, all_participants: List[MeetingParticipant]) -> str:
        """Generate relationship context."""
        connection_type = self._get_connection_type(contact.id)
        return f"Known as: {connection_type}. Open commitments: {contact.open_commitments_count}"

    def _get_context_for_contact(
        self,
        contact_id: str,
        days: int = 30
    ) -> List[ContactInteraction]:
        """Get all interactions within context window."""
        if not self.retrieval_api:
            return []

        days_before = days
        days_after = 7  # Include upcoming context

        return self.retrieval_api.get_context_window(
            contact_id,
            days_before=days_before,
            days_after=days_after
        )

    def _get_commitments_for_meeting(
        self,
        participant_ids: List[str]
    ) -> List[Commitment]:
        """Get open commitments involving meeting participants."""
        if not self.commitments:
            return []

        all_commitments = []
        for pid in participant_ids:
            commitments = self.commitments.find_commitments_by_contact(pid)
            all_commitments.extend([
                c for c in commitments
                if c.status == CommitmentStatus.ACTIVE
            ])

        return all_commitments

    def _extract_key_facts(self) -> List[Dict]:
        """Extract key facts from recent interactions for briefing."""
        # This will be enhanced when Phase 2 is merged
        # For now, return placeholder
        return [
            {
                "fact": "Context will be populated from semantic search",
                "source": "Phase 2 pending",
                "confidence": 0.0
            }
        ]

    def _get_recent_emails(self, participants: List[MeetingParticipant]) -> List[Dict]:
        """Get recent email correspondence with participants."""
        if not self.email_service:
            return []

        recent = []
        for p in participants:
            if p.contact.id:
                emails = self.email_service.get_recent_emails(p.contact.id)
                recent.extend(emails)

        # Sort by date, most recent first
        recent.sort(key=lambda e: e.get('date', ''), reverse=True)
        return recent[:10]  # Top 10 most recent


# Scheduler integration
class BriefingScheduler:
    """
    Scheduled job runner for generating pre-meeting briefings.
    Integrates with cron/system scheduler.
    """

    def __init__(self, preparation_service: PreparationService):
        self.service = preparation_service
        self._generated_briefings: List[PreparationBriefing] = []

    async def daily_check(self) -> List[PreparationBriefing]:
        """Generate briefings for tomorrow's upcoming meetings."""
        briefings = self.service.generate_upcoming_briefings(days=1, pre_meeting_hours=48)
        self._generated_briefings.extend(briefings)
        return briefings

    async def weekly_digest(self) -> List[PreparationBriefing]:
        """Generate weekly overview of upcoming meetings."""
        briefings = self.service.generate_upcoming_briefings(days=7, pre_meeting_hours=168)
        return briefings

    def get_latest_briefings(self, limit: int = 10) -> List[PreparationBriefing]:
        """Get most recently generated briefings."""
        return self._generated_briefings[-limit:]