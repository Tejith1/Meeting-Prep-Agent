"""
Phase 6 Innovation 1: Meeting Gap Detector

Identifies unresolved topics from previous meetings that may need attention
in upcoming meetings.
"""

from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime, timedelta
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from app.db.base import get_db

from app.models.models import Meeting, Contact, MemoryChunk, ActionItem, Commitment, User, MeetingParticipant
from app.models.models import MeetingSummary
from app.services.retrieval_service import RetrievalService


class MeetingGapDetector:
    """
    Detects potential gaps between previous meetings and upcoming agendas.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.retrieval = RetrievalService(db)

    async def detect_gaps(
        self,
        contact_id: UUID,
        user_id: UUID,
        upcoming_meeting_id: Optional[UUID] = None,
        agenda_items: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Detect unresolved topics and pending commitments for a contact.
        """
        # Get all previous meetings with this contact
        result = await self.db.execute(
            select(Meeting)
            .join(Meeting.participants)
            .where(and_(MeetingParticipant.contact_id == contact_id, Meeting.user_id == user_id))
            .order_by(Meeting.meeting_date.asc())
        )
        meetings = result.scalars().all()

        if not meetings:
            return {
                "contact_id": str(contact_id),
                "alerts": [],
                "summary": "No previous meetings with this contact",
            }

        # Get all unresolved questions from previous meetings
        unresolved = await self._get_unresolved_questions(meetings)

        # Get pending commitments
        pending_commitments = await self._get_pending_commitments(contact_id, user_id)

        # Get open action items
        open_actions = await self._get_open_action_items(contact_id, user_id)

        # Build alerts
        alerts = []

        # Alert for unresolved questions with no evidence of resolution
        for uq in unresolved:
            if not await self._is_resolved(uq, meetings, pending_commitments, open_actions):
                alerts.append({
                    "topic": uq["topic"],
                    "reason": f"Unresolved question from meeting '{uq['source_meeting_title']}' on {uq['source_meeting_date']}: '{uq['question']}'",
                    "source_meeting_id": str(uq["source_meeting_id"]),
                    "source_meeting_title": uq["source_meeting_title"],
                    "source_meeting_date": uq["source_meeting_date"],
                    "evidence": uq["question"],
                    "suggested_action": f"Consider addressing '{uq['topic']}' in the next meeting",
                    "severity": "medium",
                })

        # Alert for pending commitments with past deadlines
        for c in pending_commitments:
            if c.get("deadline") and c["deadline"] < datetime.utcnow():
                alerts.append({
                    "topic": "Overdue commitment",
                    "reason": f"Commitment '{c['description']}' had deadline {c['deadline']} but no completion evidence found",
                    "source_meeting_id": str(c["meeting_id"]),
                    "source_meeting_title": c["meeting_title"],
                    "source_meeting_date": c["meeting_date"],
                    "evidence": c["description"],
                    "suggested_action": "Follow up on this commitment before the next meeting",
                    "severity": "high",
                })

        # If upcoming meeting has agenda, check for missing topics
        if agenda_items:
            agenda_topics = set(agenda_items)
            for alert in alerts:
                # Check if the topic is already in agenda
                found = any(alert["topic"].lower() in item.lower() for item in agenda_topics)
                if not found:
                    alert["in_agenda"] = False
                    alert["reason"] += " (Not found in current agenda)"

        return {
            "contact_id": str(contact_id),
            "alerts": alerts,
            "summary": f"Found {len(alerts)} potential gaps from {len(meetings)} previous meetings",
        }

    async def _get_unresolved_questions(self, meetings: List[Meeting]) -> List[Dict[str, Any]]:
        """Extract unresolved questions from meeting summaries."""
        unresolved = []
        for meeting in meetings:
            if meeting.summary and meeting.summary.unresolved_questions:
                for q in meeting.summary.unresolved_questions:
                    unresolved.append({
                        "question": q,
                        "topic": self._extract_topic(q),
                        "source_meeting_id": str(meeting.id),
                        "source_meeting_title": meeting.title,
                        "source_meeting_date": meeting.meeting_date.isoformat() if meeting.meeting_date else None,
                    })
        return unresolved

    def _extract_topic(self, question: str) -> str:
        """Extract a topic label from a question."""
        # Simple topic extraction - take first few words
        words = question.split()[:8]
        return " ".join(words) + "..."

    async def _get_pending_commitments(self, contact_id: UUID, user_id: UUID) -> List[Dict[str, Any]]:
        """Get pending (active) commitments for a contact."""
        from app.models.models import Commitment
        result = await self.db.execute(
            select(Commitment).where(
                and_(
                    Commitment.user_id == user_id,
                    Commitment.contact_id == contact_id,
                    Commitment.status == "active",
                )
            )
        )
        commitments = result.scalars().all()

        pending = []
        for c in commitments:
            meeting = await self.db.get(Meeting, c.meeting_id)
            pending.append({
                "description": c.description,
                "deadline": c.deadline.isoformat() if c.deadline else None,
                "meeting_id": str(c.meeting_id),
                "meeting_title": meeting.title if meeting else "Unknown",
                "meeting_date": meeting.meeting_date.isoformat() if meeting and meeting.meeting_date else None,
            })
        return pending

    async def _get_open_action_items(self, contact_id: UUID, user_id: UUID) -> List[Dict[str, Any]]:
        """Get open action items for a contact."""
        result = await self.db.execute(
            select(ActionItem).where(
                and_(
                    ActionItem.user_id == user_id,
                    ActionItem.contact_id == contact_id,
                    ActionItem.status.in_(["pending", "in_progress"]),
                )
            )
        )
        return [
            {
                "description": ai.description,
                "status": ai.status,
                "deadline": ai.deadline.isoformat() if ai.deadline else None,
            }
            for ai in result.scalars().all()
        ]

    async def _is_resolved(
        self,
        unresolved: Dict[str, Any],
        meetings: List[Meeting],
        commitments: List[Dict[str, Any]],
        actions: List[Dict[str, Any]],
    ) -> bool:
        """Check if an unresolved question has been resolved in later meetings."""
        question = unresolved["question"].lower()
        source_meeting_id = unresolved["source_meeting_id"]

        # Look for resolution in later meetings
        source_date = None
        for m in meetings:
            if str(m.id) == source_meeting_id:
                source_date = m.meeting_date
                break

        if not source_date:
            return False

        # Check later meetings for evidence of resolution
        for meeting in meetings:
            if meeting.meeting_date and meeting.meeting_date > source_date:
                if meeting.summary:
                    # Check key takeaways and decisions
                    text = " ".join([
                        meeting.summary.overview or "",
                        meeting.summary.detailed_summary or "",
                        " ".join(meeting.summary.key_takeaways or []),
                        " ".join(meeting.summary.decisions or []),
                    ]).lower()

                    # Simple heuristic: if key terms from question appear in later summary
                    question_terms = set(question.split())
                    if any(term in text for term in question_terms if len(term) > 4):
                        return True

                # Check if a commitment was completed
                for c in commitments:
                    if c.get("meeting_id") == str(meeting.id):
                        return True

        return False


async def get_gap_detector(db: AsyncSession = Depends(get_db)) -> MeetingGapDetector:
    return MeetingGapDetector(db)