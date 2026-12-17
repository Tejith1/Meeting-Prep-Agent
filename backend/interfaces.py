"""
Interface contracts for Phases 3-4 integration.

These are the APIs that Phases 1-2 will implement.
Phases 3-4 call these interfaces to build commitment tracking
and automatic meeting preparation features.
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Protocol
from datetime import datetime
from pydantic import BaseModel


# Response models that Phases 1-2 will implement
class ContactProfile(BaseModel):
    """Contact information with memory."""
    id: str
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    relationship_level: int
    last_interaction: Optional[datetime] = None
    open_commitments_count: int = 0


class MeetingSummary(BaseModel):
    """Summary of a meeting with key facts."""
    id: str
    contact_id: str
    date: datetime
    title: str
    summary: str
    key_facts: List[dict]
    transcript_path: Optional[str] = None


class ContactInteraction(BaseModel):
    """A single interaction with a contact."""
    id: str
    contact_id: str
    timestamp: datetime
    interaction_type: str  # meeting, email, call, etc.
    summary: str
    key_facts: List[dict]
    source: str  # transcript, email, manual
    embeddings: Optional[List[float]] = None


# Phase 1 Interface Contracts
class ContactsAPI(Protocol):
    """
    Contact management API.
    To be implemented in Phase 1.
    """

    def get_contact(self, contact_id: str) -> Optional[ContactProfile]:
        """Get a contact by ID."""
        ...

    def search_contacts(self, query: str) -> List[ContactProfile]:
        """Search contacts by name or email."""
        ...

    def create_contact(self, name: str, email: Optional[str] = None) -> ContactProfile:
        """Create a new contact."""
        ...

    def get_contact_count(self, contact_id: str) -> int:
        """Get count of interactions with this contact."""
        ...


# Phase 2 Interface Contracts
class RetrievalAPI(Protocol):
    """
    Semantic search and retrieval API.
    To be implemented in Phase 2.
    """

    def semantic_search(
        self,
        query: str,
        contact_id: Optional[str] = None,
        limit: int = 10,
        include_embeddings: bool = False
    ) -> List[ContactInteraction]:
        """
        Semantic search across interactions.
        Optionally filter by contact_id.
        """
        ...

    def get_interactions_by_contact(self, contact_id: str) -> List[ContactInteraction]:
        """Get all interactions for a contact, sorted by date."""
        ...

    def get_context_window(
        self,
        contact_id: str,
        days_before: int = 30,
        days_after: int = 7
    ) -> List[ContactInteraction]:
        """Get interactions within a context window for a meeting."""
        ...


class MeetingAPI(Protocol):
    """
    Meeting management API.
    To be implemented in Phase 1.
    """

    def get_meeting_summaries(
        self,
        contact_id: Optional[str] = None,
        limit: int = 50
    ) -> List[MeetingSummary]:
        """Get meeting summaries, optionally filtered by contact."""
        ...

    def get_meeting_summary(self, meeting_id: str) -> Optional[MeetingSummary]:
        """Get a specific meeting summary."""
        ...


# Phase 4 Calendar Integration
class CalendarAPI(Protocol):
    """
    Google Calendar integration.
    To be implemented in Phase 4.
    """

    def get_upcoming_meetings(self, days: int = 7) -> List[dict]:
        """Get upcoming meetings from Google Calendar."""
        ...

    def get_participants(self, meeting_id: str) -> List[ContactProfile]:
        """Get participants for a meeting."""
        ...


# Stub implementations for initial development
class StubContactsAPI:
    """Stub for development before Phase 1 implementation."""

    def get_contact(self, contact_id: str) -> Optional[ContactProfile]:
        return ContactProfile(
            id=contact_id,
            name=f"Contact {contact_id}",
            relationship_level=0,
            open_commitments_count=0
        )

    def search_contacts(self, query: str) -> List[ContactProfile]:
        return [ContactProfile(
            id="stub-1",
            name=query,
            relationship_level=1,
            open_commitments_count=0
        )]

    def create_contact(self, name: str, email: Optional[str] = None) -> ContactProfile:
        return ContactProfile(
            id=f"stub-{hash(name)}",
            name=name,
            email=email,
            relationship_level=0,
            open_commitments_count=0
        )

    def get_contact_count(self, contact_id: str) -> int:
        return 0


class StubRetrievalAPI:
    """Stub for development before Phase 2 implementation."""

    def semantic_search(
        self,
        query: str,
        contact_id: Optional[str] = None,
        limit: int = 10,
        include_embeddings: bool = False
    ) -> List[ContactInteraction]:
        return [
            ContactInteraction(
                id=f"stub-{i}",
                contact_id=contact_id or "stub",
                timestamp=datetime.now(),
                interaction_type="meeting",
                summary=f"Stub result for: {query}",
                key_facts=[],
                source="stub"
            )
            for i in range(min(limit, 5))
        ]

    def get_interactions_by_contact(self, contact_id: str) -> List[ContactInteraction]:
        return []

    def get_context_window(
        self,
        contact_id: str,
        days_before: int = 30,
        days_after: int = 7
    ) -> List[ContactInteraction]:
        return []


# Global service locator (will be replaced by DI in final implementation)
_contacts_api: Optional[ContactsAPI] = None
_retrieval_api: Optional[RetrievalAPI] = None
_meeting_api: Optional[MeetingAPI] = None

def get_contacts_api() -> ContactsAPI:
    global _contacts_api
    if _contacts_api is None:
        _contacts_api = StubContactsAPI()
    return _contacts_api

def get_retrieval_api() -> RetrievalAPI:
    global _retrieval_api
    if _retrieval_api is None:
        _retrieval_api = StubRetrievalAPI()
    return _retrieval_api

def get_meeting_api() -> Optional[MeetingAPI]:
    return _meeting_api

def set_contacts_api(api: ContactsAPI):
    global _contacts_api
    _contacts_api = api

def set_retrieval_api(api: RetrievalAPI):
    global _retrieval_api
    _retrieval_api = api

def set_meeting_api(api: MeetingAPI):
    global _meeting_api
    _meeting_api = api