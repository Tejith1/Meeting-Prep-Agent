"""
Phase 6 Innovation 3: Smart Agenda Generator

Generates personalized meeting agendas based on historical context,
pending commitments, unresolved topics, and user preferences.
"""

import uuid
from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from app.db.base import get_db

from app.models.models import (
    Meeting, MeetingAgenda, MeetingAgendaItem, Contact,
    ActionItem, Commitment, MeetingSummary, User, MeetingParticipant
)
from app.services.gap_detector import MeetingGapDetector
from app.services.personalization import PersonalizationEngine
from app.services.gemini_service import gemini_service


class AgendaGenerator:
    """
    Generates personalized meeting agendas using historical context and AI.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.gap_detector = MeetingGapDetector(db)
        self.personalization = PersonalizationEngine(db)

    async def generate_agenda(
        self,
        meeting_id: UUID,
        user_id: UUID,
        purpose: Optional[str] = None,
    ) -> MeetingAgenda:
        """
        Generate a smart agenda for an upcoming meeting.
        """
        meeting = await self.db.get(Meeting, meeting_id)
        if not meeting:
            raise ValueError("Meeting not found")

        # Get participants
        participants = await self._get_meeting_participants(meeting)

        # Get historical context
        context = await self._gather_context(meeting, user_id, participants)

        # Detect gaps
        gap_alerts = []
        for p in participants:
            if p.contact_id:
                gaps = await self.gap_detector.detect_gaps(
                    contact_id=p.contact_id,
                    user_id=user_id,
                    upcoming_meeting_id=meeting_id,
                )
                gap_alerts.extend(gaps.get("alerts", []))

        # Get user preferences
        prefs = await self.personalization.get_preferences(user_id)

        # Build agenda items
        agenda_items = await self._build_agenda_items(
            meeting, context, gap_alerts, prefs, purpose
        )

        # Create or update agenda
        result = await self.db.execute(
            select(MeetingAgenda).where(
                and_(MeetingAgenda.meeting_id == meeting_id, MeetingAgenda.user_id == user_id)
            )
        )
        agenda = result.scalar_one_or_none()

        if not agenda:
            agenda = MeetingAgenda(
                id=uuid.uuid4(),
                user_id=user_id,
                meeting_id=meeting_id,
                agenda_content=[item.to_dict() for item in agenda_items],
                status="draft",
            )
            self.db.add(agenda)
        else:
            agenda.agenda_content = [item.to_dict() for item in agenda_items]
            agenda.updated_at = datetime.utcnow()

        await self.db.flush()

        # Create agenda items
        for idx, item in enumerate(agenda_items):
            agenda_item = MeetingAgendaItem(
                id=uuid.uuid4(),
                agenda_id=agenda.id,
                description=item.description,
                reason=item.reason,
                source_reference=item.source_reference,
                status=item.status,
                order_index=idx,
            )
            self.db.add(agenda_item)

        await self.db.commit()
        return agenda

    async def _get_meeting_participants(self, meeting: Meeting) -> List[Dict[str, Any]]:
        """Get meeting participants with contact info."""
        result = await self.db.execute(
            select(MeetingParticipant).where(MeetingParticipant.meeting_id == meeting.id)
        )
        participants = []
        for mp in result.scalars().all():
            contact = await self.db.get(Contact, mp.contact_id)
            participants.append({
                "participant_id": str(mp.id),
                "contact_id": str(mp.contact_id),
                "contact_name": contact.full_name if contact else None,
                "role": mp.role,
            })
        return participants

    async def _gather_context(
        self,
        meeting: Meeting,
        user_id: UUID,
        participants: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Gather all relevant historical context for the meeting."""
        context = {
            "previous_meetings": [],
            "pending_commitments": [],
            "open_action_items": [],
            "unresolved_topics": [],
            "recent_decisions": [],
        }

        for p in participants:
            if not p.get("contact_id"):
                continue

            contact_id = uuid.UUID(p["contact_id"])

            # Get previous meetings with this contact
            result = await self.db.execute(
                select(Meeting)
                .join(Meeting.participants)
                .where(and_(MeetingParticipant.contact_id == contact_id, Meeting.user_id == user_id))
                .order_by(Meeting.meeting_date.desc())
                .limit(5)
            )
            prev_meetings = result.scalars().all()
            for m in prev_meetings:
                context["previous_meetings"].append({
                    "meeting_id": str(m.id),
                    "title": m.title,
                    "date": m.meeting_date.isoformat() if m.meeting_date else None,
                    "summary": m.summary.overview if m.summary else None,
                })

            # Get pending commitments
            result = await self.db.execute(
                select(Commitment).where(
                    and_(
                        Commitment.user_id == user_id,
                        Commitment.contact_id == contact_id,
                        Commitment.status == "active",
                    )
                )
            )
            for c in result.scalars().all():
                context["pending_commitments"].append({
                    "description": c.description,
                    "deadline": c.deadline.isoformat() if c.deadline else None,
                    "source_meeting_id": str(c.meeting_id) if c.meeting_id else None,
                })

            # Get open action items
            result = await self.db.execute(
                select(ActionItem).where(
                    and_(
                        ActionItem.user_id == user_id,
                        ActionItem.contact_id == contact_id,
                        ActionItem.status.in_(["pending", "in_progress"]),
                    )
                )
            )
            for ai in result.scalars().all():
                context["open_action_items"].append({
                    "description": ai.description,
                    "deadline": ai.deadline.isoformat() if ai.deadline else None,
                    "status": ai.status,
                })

            # Get unresolved topics from summaries
            for m in prev_meetings:
                if m.summary and m.summary.unresolved_questions:
                    for q in m.summary.unresolved_questions:
                        context["unresolved_topics"].append({
                            "question": q,
                            "source_meeting_id": str(m.id),
                            "source_meeting_title": m.title,
                        })

            # Get recent decisions
            for m in prev_meetings[:3]:
                if m.summary and m.summary.decisions:
                    for d in m.summary.decisions:
                        context["recent_decisions"].append({
                            "decision": d,
                            "source_meeting_title": m.title,
                            "source_meeting_date": m.meeting_date.isoformat() if m.meeting_date else None,
                        })

        return context

    async def _build_agenda_items(
        self,
        meeting: Meeting,
        context: Dict[str, Any],
        gap_alerts: List[Dict[str, Any]],
        prefs: Dict[str, Any],
        purpose: Optional[str] = None,
    ) -> List["AgendaItem"]:
        """Build agenda items from context using AI."""
        agenda_items = []

        # Use Gemini to generate agenda
        prompt = self._build_agenda_prompt(meeting, context, gap_alerts, prefs, purpose)

        try:
            response = await gemini_service.model.generate_content_async(
                prompt,
                generation_config=gemini_service.GenerationConfig(
                    response_mime_type="application/json",
                    temperature=0.4,
                )
            )
            import json
            ai_items = json.loads(response.text)
        except Exception:
            ai_items = {"items": []}

        # Convert AI items to AgendaItem objects
        for i, item_data in enumerate(ai_items.get("items", [])):
            agenda_items.append(AgendaItem(
                description=item_data.get("description", ""),
                reason=item_data.get("reason", ""),
                source_reference=item_data.get("source_reference"),
                status="pending",
                order_index=i,
            ))

        # Add gap alerts as high-priority items
        for alert in gap_alerts:
            if alert.get("severity") == "high":
                agenda_items.insert(0, AgendaItem(
                    description=f"⚠️ {alert['topic']}: {alert['reason']}",
                    reason="Meeting gap detected",
                    source_reference=f"gap_detector:{alert.get('source_meeting_id')}",
                    status="pending",
                    order_index=-1,
                ))

        return agenda_items

    def _build_agenda_prompt(
        self,
        meeting: Meeting,
        context: Dict[str, Any],
        gap_alerts: List[Dict[str, Any]],
        prefs: Dict[str, Any],
        purpose: Optional[str] = None,
    ) -> str:
        """Build the prompt for AI agenda generation."""
        return f"""You are MeetMind's Smart Agenda Generator. Create a structured meeting agenda based on historical context.

MEETING:
- Title: {meeting.title}
- Date: {meeting.meeting_date.isoformat() if meeting.meeting_date else 'TBD'}
- Purpose: {purpose or meeting.description or 'Not specified'}

USER PREFERENCES:
- Briefing length: {prefs.get('briefing_length', 'standard')}
- Format: {prefs.get('briefing_format', 'structured')}
- Tone: {prefs.get('preferred_tone', 'professional')}
- Include unresolved: {prefs.get('include_unresolved', True)}
- Include commitments: {prefs.get('include_commitments', True)}

HISTORICAL CONTEXT:
Previous meetings: {len(context['previous_meetings'])}
Pending commitments: {len(context['pending_commitments'])}
Open action items: {len(context['open_action_items'])}
Unresolved topics: {len(context['unresolved_topics'])}
Recent decisions: {len(context['recent_decisions'])}

GAP ALERTS (high priority): {len(gap_alerts)}
{chr(10).join([f"- {a['topic']}: {a['reason']}" for a in gap_alerts[:5]])}

PREVIOUS MEETINGS:
{chr(10).join([f"- {m['title']} ({m['date']}): {m['summary'][:100] if m['summary'] else 'No summary'}" for m in context['previous_meetings'][:5]])}

PENDING COMMITMENTS:
{chr(10).join([f"- {c['description']} (deadline: {c.get('deadline', 'none')})" for c in context['pending_commitments'][:10]])}

UNRESOLVED TOPICS:
{chr(10).join([f"- {u['question']} (from {u['source_meeting_title']})" for u in context['unresolved_topics'][:10]])}

Return ONLY valid JSON with this structure:
{{
  "items": [
    {{
      "description": "Agenda item description",
      "reason": "Why this item is included (reference to source)",
      "source_reference": "reference to meeting/commitment/action item",
      "priority": "high|medium|low"
    }}
  ]
}}

Generate 5-8 focused agenda items. Prioritize:
1. Gap alerts (high severity)
2. Pending commitments with upcoming deadlines
3. Unresolved topics from previous meetings
4. Open action items
5. Recent decisions that need follow-up
6. Meeting purpose/topic
"""


class AgendaItem:
    def __init__(
        self,
        description: str,
        reason: str,
        source_reference: Optional[str] = None,
        status: str = "pending",
        order_index: int = 0,
    ):
        self.description = description
        self.reason = reason
        self.source_reference = source_reference
        self.status = status
        self.order_index = order_index

    def to_dict(self) -> Dict[str, Any]:
        return {
            "description": self.description,
            "reason": self.reason,
            "source_reference": self.source_reference,
            "status": self.status,
            "order_index": self.order_index,
        }


async def get_agenda_generator(db: AsyncSession = Depends(get_db)) -> AgendaGenerator:
    return AgendaGenerator(db)