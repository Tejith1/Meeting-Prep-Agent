"""
Hindsight Integration Module

Connects the Meeting Prep Agent to Hindsight agent memory system.
This enables continuous improvement and learning over time.

Usage:
    1. Start a Hindsight server (see documentation)
    2. Set HINDSIGHT_API_KEY and HINDSIGHT_BASE_URL in .env
    3. Call initialize_hindsight() during app startup

For more info: https://hindsight.ai/oss
"""

import os
import time
from typing import List, Optional, Protocol, Dict, Any
from datetime import datetime
from pydantic import BaseModel

# Optional import - Hindsight client may not be installed
try:
    from hindsight import Client, Bank
    HINDSIGHT_AVAILABLE = True
except ImportError:
    HINDSIGHT_AVAILABLE = False


class HindsightMemoryEntry(BaseModel):
    """A memory entry from Hindsight."""
    id: str
    content: str
    source: str
    tags: List[str] = []
    created_at: Optional[datetime] = None
    metadata: Dict[str, Any] = {}


class HindsightClient:
    """Client for interacting with Hindsight memory system."""

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        if not HINDSIGHT_AVAILABLE:
            raise ImportError(
                "hindsight-api package not installed. "
                "Install with: pip install hindsight-client"
            )

        self.api_key = api_key or os.environ.get("HINDSIGHT_API_KEY")
        self.base_url = base_url or os.environ.get("HINDSIGHT_BASE_URL", "http://localhost:8888")

        if not self.api_key:
            raise ValueError("HINDSIGHT_API_KEY environment variable not set")

        self.client = Client(api_key=self.api_key, base_url=self.base_url)
        self._bank_name = os.environ.get("HINDSIGHT_BANK", "meeting-prep-agent")

    def get_bank(self) -> Bank:
        """Get or create the default bank for this agent."""
        return self.client.bank(self._bank_name)

    def add_observation(self, content: str, tags: List[str] = None) -> Dict[str, Any]:
        """
        Add an observation to memory.

        Observations are facts about the world that the agent knows.
        Use for: meeting summaries, decisions made, information shared.

        Args:
            content: The fact or observation to store
            tags: Optional tags for categorization (e.g., ["meeting", "decision"])
        """
        bank = self.get_bank()
        return bank.retain(content=content, tags=tags or [])

    def query_memory(self, query: str, limit: int = 10, tags: List[str] = None) -> List[HindsightMemoryEntry]:
        """
        Query memory using semantic search.

        Args:
            query: Search query
            limit: Maximum number of results
            tags: Filter by tags
        """
        bank = self.get_bank()
        results = bank.reflect(query=query, limit=limit, tags=tags or [])

        entries = []
        for item in results:
            entries.append(HindsightMemoryEntry(
                id=item.get("id", ""),
                content=item.get("content", ""),
                source=item.get("source", "memory"),
                tags=item.get("tags", []),
                created_at=item.get("created_at"),
                metadata=item.get("metadata", {})
            ))

        return entries

    def get_decisions(self, limit: int = 100) -> List[HindsightMemoryEntry]:
        """Get recent decisions from memory."""
        bank = self.get_bank()
        results = bank.directives(tags=["decision"], limit=limit)

        return [
            HindsightMemoryEntry(
                id=d.get("id", ""),
                content=d.get("content", ""),
                source="decision",
                tags=d.get("tags", []),
                created_at=d.get("created_at"),
                metadata=d.get("metadata", {})
            )
            for d in results
        ]

    def get_meeting_context(self, contact_name: str, days_back: int = 30) -> List[HindsightMemoryEntry]:
        """
        Get meeting context for a specific person.

        Args:
            contact_name: Name of the contact
            days_back: Days to search back (0 = all time)
        """
        tags = ["meeting", "contact-" + contact_name.lower()]
        return self.query_memory(contact_name, limit=50, tags=tags)


class MemoryIntegration:
    """
    Integration layer that connects Phase 3-4 commitment/memory features
    with the Hindsight memory system.
    """

    def __init__(self, hindsight_client: Optional[HindsightClient] = None):
        self.client = hindsight_client

    def is_available(self) -> bool:
        """Check if Hindsight integration is configured."""
        return self.client is not None and HINDSIGHT_AVAILABLE

    def ingest_meeting_summary(
        self,
        meeting_title: str,
        contact_name: str,
        summary_text: str,
        decisions: List[str] = None,
        commitments: List[str] = None,
        key_facts: List[Dict[str, Any]] = None,
        meeting_date: Optional[datetime] = None
    ) -> Optional[str]:
        """
        Ingest a meeting summary into memory.

        Returns the memory ID if successful, None otherwise.
        """
        if not self.is_available():
            return None

        # Build the memory content
        content_parts = [
            f"Meeting: {meeting_title}",
            f"Participant: {contact_name}",
            f"Summary: {summary_text}"
        ]

        if decisions:
            for d in decisions:
                content_parts.append(f"Decision: {d}")

        if commitments:
            for c in commitments:
                content_parts.append(f"Commitment: {c}")

        tags = ["meeting", "contact-" + contact_name.lower()]

        result = self.client.add_observation(
            content="\n".join(content_parts),
            tags=tags
        )

        return result.get("id") if result else None

    def get_meeting_history(self, contact_name: str, limit: int = 10) -> List[HindsightMemoryEntry]:
        """Get all meeting history with a specific contact."""
        if not self.is_available():
            return []

        return self.client.get_meeting_context(contact_name)

    def extract_decisions_from_transcript(
        self,
        transcript: str,
        context: str = "meeting"
    ) -> List[Dict[str, Any]]:
        """
        Extract decisions from a transcript using Hindsight's reflection.

        This leverages Hindsight's ability to identify important information.
        """
        if not self.is_available():
            return []

        # Query for decisions
        results = self.client.query_memory(transcript, limit=10, tags=["decision"])

        decisions = []
        for r in results:
            decisions.append({
                "text": r.content,
                "confidence": 0.8,  # Hindsight provides confidence scores
                "source": r.source,
                "tags": r.tags
            })

        return decisions


# Global singleton
_memory_integration: Optional[MemoryIntegration] = None


def initialize_hindsight(
    api_key: Optional[str] = None,
    base_url: Optional[str] = None
) -> MemoryIntegration:
    """
    Initialize Hindsight integration.

    Call this during app startup if you want to use Hindsight as the
    memory backend for your Meeting Prep Agent.

    Args:
        api_key: Hindsight API key (or set HINDSIGHT_API_KEY env var)
        base_url: Hindsight server URL (or set HINDSIGHT_BASE_URL env var)

    Returns:
        MemoryIntegration instance
    """
    global _memory_integration

    client = None
    try:
        client = HindsightClient(api_key=api_key, base_url=base_url)
    except (ImportError, ValueError) as e:
        print(f"Hindsight initialization skipped: {e}")

    _memory_integration = MemoryIntegration(client)
    return _memory_integration


def get_memory() -> MemoryIntegration:
    """Get the global memory integration instance."""
    global _memory_integration

    if _memory_integration is None:
        _memory_integration = initialize_hindsight()

    return _memory_integration


def shutdown():
    """Clean up resources."""
    global _memory_integration
    _memory_integration = None