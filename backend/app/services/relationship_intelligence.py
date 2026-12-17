"""
Phase 6 Innovation 4: Relationship Intelligence Dashboard

Provides transparent interaction analytics for each contact.
"""

from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime, timedelta
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func, extract
from app.db.base import get_db

from app.models.models import (
    Contact, Meeting, Commitment, ActionItem, MeetingSummary,
    User, MeetingParticipant, ContactInsight
)
from app.services.gemini_service import gemini_service


class RelationshipIntelligence:
    """
    Generates relationship analytics for contacts based on observable data.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate_insights(self, contact_id: UUID, user_id: UUID) -> Dict[str, Any]:
        """
        Generate comprehensive relationship intelligence for a contact.
        """
        # Get contact
        contact = await self.db.get(Contact, contact_id)
        if not contact or str(contact.user_id) != str(user_id):
            raise ValueError("Contact not found")

        # Gather all metrics
        meetings = await self._get_meetings(contact_id, user_id)
        commitments = await self._get_commitments(contact_id, user_id)
        action_items = await self._get_action_items(contact_id, user_id)
        summaries = await self._get_summaries(meetings)

        insights = {
            "contact_id": str(contact_id),
            "contact_name": contact.full_name,
            "total_meetings": len(meetings),
            "last_interaction": meetings[0].meeting_date.isoformat() if meetings and meetings[0].meeting_date else None,
            "interaction_frequency": self._calculate_frequency(meetings),
            "pending_commitments": self._count_pending_commitments(commitments),
            "overdue_commitments": self._count_overdue_commitments(commitments),
            "completed_commitments": self._count_completed_commitments(commitments),
            "commitment_completion_rate": self._calculate_completion_rate(commitments),
            "repeated_topics": await self._find_repeated_topics(summaries),
            "unresolved_topics": await self._get_unresolved_topics(summaries),
            "avg_followup_time": self._calculate_avg_followup_time(commitments),
            "meeting_activity_timeline": self._build_timeline(meetings),
            "commitment_trend": self._build_commitment_trend(commitments),
            "action_item_status": self._count_action_item_status(action_items),
            "topic_frequency": self._build_topic_frequency(summaries),
        }

        # Generate AI insights
        ai_insights = await self._generate_ai_insights(contact, insights)
        insights["ai_insights"] = ai_insights

        # Store insights
        await self._store_insights(contact_id, user_id, insights)

        return insights

    async def _get_meetings(self, contact_id: UUID, user_id: UUID) -> List[Meeting]:
        result = await self.db.execute(
            select(Meeting)
            .join(Meeting.participants)
            .where(and_(MeetingParticipant.contact_id == contact_id, Meeting.user_id == user_id))
            .order_by(Meeting.meeting_date.desc())
        )
        return result.scalars().all()

    async def _get_commitments(self, contact_id: UUID, user_id: UUID) -> List[Commitment]:
        result = await self.db.execute(
            select(Commitment).where(
                and_(Commitment.user_id == user_id, Commitment.contact_id == contact_id)
            )
        )
        return result.scalars().all()

    async def _get_action_items(self, contact_id: UUID, user_id: UUID) -> List[ActionItem]:
        result = await self.db.execute(
            select(ActionItem).where(
                and_(ActionItem.user_id == user_id, ActionItem.contact_id == contact_id)
            )
        )
        return result.scalars().all()

    async def _get_summaries(self, meetings: List[Meeting]) -> List[MeetingSummary]:
        summary_ids = [m.summary_id for m in meetings if m.summary_id]
        if not summary_ids:
            return []
        result = await self.db.execute(
            select(MeetingSummary).where(MeetingSummary.id.in_(summary_ids))
        )
        return result.scalars().all()

    def _calculate_frequency(self, meetings: List[Meeting]) -> str:
        """Calculate interaction frequency."""
        if len(meetings) < 2:
            return "insufficient_data"

        dates = [m.meeting_date for m in meetings if m.meeting_date]
        if len(dates) < 2:
            return "insufficient_data"

        dates.sort()
        intervals = [(dates[i+1] - dates[i]).days for i in range(len(dates)-1)]
        avg_days = sum(intervals) / len(intervals)

        if avg_days <= 7:
            return "weekly"
        elif avg_days <= 30:
            return "monthly"
        elif avg_days <= 90:
            return "quarterly"
        else:
            return "occasional"

    def _count_pending_commitments(self, commitments: List[Commitment]) -> int:
        return sum(1 for c in commitments if c.status == "active")

    def _count_overdue_commitments(self, commitments: List[Commitment]) -> int:
        now = datetime.utcnow()
        return sum(1 for c in commitments if c.status == "active" and c.deadline and c.deadline < now)

    def _count_completed_commitments(self, commitments: List[Commitment]) -> int:
        return sum(1 for c in commitments if c.status == "completed")

    def _calculate_completion_rate(self, commitments: List[Commitment]) -> float:
        if not commitments:
            return 0.0
        completed = sum(1 for c in commitments if c.status == "completed")
        total = len(commitments)
        return round(completed / total, 2)

    async def _find_repeated_topics(self, summaries: List[MeetingSummary]) -> List[Dict[str, Any]]:
        """Find topics that appear across multiple meetings."""
        topic_counts = {}
        for s in summaries:
            if s.topics:
                for t in s.topics:
                    title = t.get("title", "").lower()
                    if title:
                        topic_counts[title] = topic_counts.get(title, 0) + 1

        repeated = [
            {"topic": k, "count": v}
            for k, v in topic_counts.items()
            if v > 1
        ]
        return sorted(repeated, key=lambda x: x["count"], reverse=True)[:10]

    async def _get_unresolved_topics(self, summaries: List[MeetingSummary]) -> List[Dict[str, Any]]:
        """Collect unresolved topics from all meetings."""
        unresolved = []
        for s in summaries:
            if s.unresolved_questions:
                for q in s.unresolved_questions:
                    unresolved.append({
                        "question": q,
                        "source_summary_id": str(s.id),
                    })
        return unresolved

    def _calculate_avg_followup_time(self, commitments: List[Commitment]) -> Optional[float]:
        """Calculate average days to complete commitments."""
        completed = [c for c in commitments if c.status == "completed" and c.completed_at and c.deadline]
        if not completed:
            return None

        total_days = sum(
            (c.completed_at - c.created_at).days
            for c in completed
        )
        return round(total_days / len(completed), 1)

    def _build_timeline(self, meetings: List[Meeting]) -> List[Dict[str, Any]]:
        """Build meeting activity timeline."""
        timeline = []
        for m in meetings:
            timeline.append({
                "meeting_id": str(m.id),
                "title": m.title,
                "date": m.meeting_date.isoformat() if m.meeting_date else None,
                "has_summary": m.summary_id is not None,
                "status": m.status,
            })
        return timeline

    def _build_commitment_trend(self, commitments: List[Commitment]) -> Dict[str, List[int]]:
        """Build commitment creation/completion trend by month."""
        from collections import defaultdict

        created_by_month = defaultdict(int)
        completed_by_month = defaultdict(int)

        for c in commitments:
            if c.created_at:
                key = c.created_at.strftime("%Y-%m")
                created_by_month[key] += 1
            if c.completed_at:
                key = c.completed_at.strftime("%Y-%m")
                completed_by_month[key] += 1

        # Get last 12 months
        months = sorted(set(list(created_by_month.keys()) + list(completed_by_month.keys())))[-12:]

        return {
            "months": months,
            "created": [created_by_month.get(m, 0) for m in months],
            "completed": [completed_by_month.get(m, 0) for m in months],
        }

    def _count_action_item_status(self, actions: List[ActionItem]) -> Dict[str, int]:
        statuses = {}
        for a in actions:
            statuses[a.status] = statuses.get(a.status, 0) + 1
        return statuses

    def _build_topic_frequency(self, summaries: List[MeetingSummary]) -> List[Dict[str, Any]]:
        """Build topic frequency across all meetings."""
        topic_counts = {}
        for s in summaries:
            if s.topics:
                for t in s.topics:
                    title = t.get("title", "").lower()
                    if title:
                        topic_counts[title] = topic_counts.get(title, 0) + 1

        return [
            {"topic": k, "count": v}
            for k, v in sorted(topic_counts.items(), key=lambda x: x[1], reverse=True)
        ][:15]

    async def _generate_ai_insights(
        self, contact: Contact, insights: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Generate AI-powered relationship insights."""
        prompt = f"""Analyze this relationship data for contact {contact.full_name} and provide 3-5 actionable insights.

RELATIONSHIP DATA:
- Total meetings: {insights['total_meetings']}
- Interaction frequency: {insights['interaction_frequency']}
- Pending commitments: {insights['pending_commitments']}
- Overdue commitments: {insights['overdue_commitments']}
- Completion rate: {insights['commitment_completion_rate']}
- Repeated topics: {insights['repeated_topics']}
- Unresolved topics: {len(insights['unresolved_topics'])}
- Avg follow-up time: {insights['avg_followup_time']} days

Provide specific, evidence-based insights. Do not make speculative judgments about personality or trustworthiness.
Focus on: preparation priorities, risk areas, relationship health indicators, actionable recommendations.

Return ONLY valid JSON:
{{
  "insights": [
    {{"type": "preparation|risk|opportunity|health", "title": "Insight title", "description": "Evidence-based explanation", "priority": "high|medium|low"}}
  ]
}}"""

        try:
            response = await gemini_service.model.generate_content_async(
                prompt,
                generation_config=gemini_service.GenerationConfig(
                    response_mime_type="application/json",
                    temperature=0.4,
                )
            )
            import json
            return json.loads(response.text).get("insights", [])
        except Exception:
            return []

    async def _store_insights(
        self, contact_id: UUID, user_id: UUID, insights: Dict[str, Any]
    ):
        """Store generated insights in the database."""
        # Store AI insights
        for insight in insights.get("ai_insights", []):
            ci = ContactInsight(
                id=uuid.uuid4(),
                user_id=user_id,
                contact_id=contact_id,
                insight_type=insight.get("type", "general"),
                insight_content=insight,
                source_reference="relationship_intelligence",
            )
            self.db.add(ci)

        # Store key metrics
        for metric_name, value in [
            ("completion_rate", insights.get("commitment_completion_rate")),
            ("overdue_count", insights.get("overdue_commitments")),
            ("interaction_frequency", insights.get("interaction_frequency")),
        ]:
            ci = ContactInsight(
                id=uuid.uuid4(),
                user_id=user_id,
                contact_id=contact_id,
                insight_type=f"metric_{metric_name}",
                insight_content={"value": value},
                source_reference="relationship_intelligence",
            )
            self.db.add(ci)

        await self.db.flush()


async def get_relationship_intelligence(db: AsyncSession = Depends(get_db)) -> RelationshipIntelligence:
    return RelationshipIntelligence(db)