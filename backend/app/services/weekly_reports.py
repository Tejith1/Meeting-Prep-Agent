"""
Phase 6 Innovation 7: Weekly Meeting Intelligence Report

Generates a weekly summary of meeting activity, commitments, and priorities.
"""

from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime, timedelta
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from app.db.base import get_db

from app.models.models import (
    Meeting, Commitment, ActionItem, WeeklyReport, User, MeetingSummary
)
from app.services.gemini_service import gemini_service


class WeeklyReportGenerator:
    """
    Generates weekly intelligence reports for users.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate_report(
        self,
        user_id: UUID,
        period_start: datetime,
        period_end: datetime,
    ) -> WeeklyReport:
        """
        Generate a weekly report for the given period.
        """
        # Check for existing report
        result = await self.db.execute(
            select(WeeklyReport).where(
                and_(
                    WeeklyReport.user_id == user_id,
                    WeeklyReport.period_start == period_start,
                    WeeklyReport.period_end == period_end,
                )
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            return existing

        # Gather data for the period
        meetings = await self._get_meetings(user_id, period_start, period_end)
        commitments = await self._get_commitments(user_id, period_start, period_end)
        action_items = await self._get_action_items(user_id, period_start, period_end)

        # Build report content
        report_content = await self._build_report_content(
            user_id, meetings, commitments, action_items, period_start, period_end
        )

        report = WeeklyReport(
            id=uuid.uuid4(),
            user_id=user_id,
            period_start=period_start,
            period_end=period_end,
            report_content=report_content,
            status="generated",
        )
        self.db.add(report)
        await self.db.commit()
        await self.db.refresh(report)
        return report

    async def _get_meetings(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> List[Meeting]:
        result = await self.db.execute(
            select(Meeting).where(
                and_(
                    Meeting.user_id == user_id,
                    Meeting.meeting_date >= start,
                    Meeting.meeting_date <= end,
                )
            ).order_by(Meeting.meeting_date.asc())
        )
        return result.scalars().all()

    async def _get_commitments(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> List:
        from app.models.models import Commitment
        result = await self.db.execute(
            select(Commitment).where(
                and_(
                    Commitment.user_id == user_id,
                    Commitment.created_at >= start,
                    Commitment.created_at <= end,
                )
            )
        )
        return result.scalars().all()

    async def _get_action_items(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> List:
        result = await self.db.execute(
            select(ActionItem).where(
                and_(
                    ActionItem.user_id == user_id,
                    ActionItem.created_at >= start,
                    ActionItem.created_at <= end,
                )
            )
        )
        return result.scalars().all()

    async def _build_report_content(
        self,
        user_id: UUID,
        meetings: List[Meeting],
        commitments: List,
        action_items: List,
        period_start: datetime,
        period_end: datetime,
    ) -> Dict[str, Any]:
        """Build structured report content."""
        now = datetime.utcnow()

        # Meeting metrics
        total_meetings = len(meetings)
        completed_meetings = sum(1 for m in meetings if m.status == "completed")

        # Commitment metrics
        new_commitments = sum(1 for c in commitments if c.status == "active")
        completed_commitments = sum(1 for c in commitments if c.status == "completed")
        overdue_commitments = sum(
            1 for c in commitments
            if c.status == "active" and c.deadline and c.deadline < now
        )

        # Action item metrics
        total_actions = len(action_items)
        completed_actions = sum(1 for ai in action_items if ai.status == "completed")
        pending_actions = sum(1 for ai in action_items if ai.status in ["pending", "in_progress"])
        overdue_actions = sum(
            1 for ai in action_items
            if ai.status in ["pending", "in_progress"] and ai.deadline and ai.deadline < now
        )

        # Important decisions from meetings
        important_decisions = []
        for m in meetings:
            if m.summary and m.summary.decisions:
                for d in m.summary.decisions:
                    important_decisions.append({
                        "decision": d,
                        "meeting_title": m.title,
                        "meeting_date": m.meeting_date.isoformat() if m.meeting_date else None,
                    })

        # Unresolved topics
        unresolved_topics = []
        for m in meetings:
            if m.summary and m.summary.unresolved_questions:
                for q in m.summary.unresolved_questions:
                    unresolved_topics.append({
                        "question": q,
                        "meeting_title": m.title,
                        "meeting_date": m.meeting_date.isoformat() if m.meeting_date else None,
                    })

        # Upcoming priorities
        upcoming_priorities = []
        # Add overdue commitments
        for c in commitments:
            if c.status == "active" and c.deadline and c.deadline < now:
                upcoming_priorities.append({
                    "type": "overdue_commitment",
                    "description": c.description,
                    "deadline": c.deadline.isoformat(),
                    "priority": "high",
                })
        # Add upcoming deadlines
        for c in commitments:
            if c.status == "active" and c.deadline and c.deadline >= now and c.deadline < now + timedelta(days=14):
                upcoming_priorities.append({
                    "type": "upcoming_deadline",
                    "description": c.description,
                    "deadline": c.deadline.isoformat(),
                    "priority": "medium",
                })

        # Frequently discussed subjects
        from collections import Counter
        all_topics = []
        for m in meetings:
            if m.summary and m.summary.topics:
                for t in m.summary.topics:
                    all_topics.append(t.get("title", ""))
        topic_freq = Counter(all_topics).most_common(5)

        # Generate AI narrative summary
        narrative = await self._generate_narrative(
            total_meetings, important_decisions, new_commitments,
            completed_commitments, unresolved_topics, upcoming_priorities
        )

        return {
            "period": {
                "start": period_start.isoformat(),
                "end": period_end.isoformat(),
            },
            "summary": narrative,
            "metrics": {
                "total_meetings": total_meetings,
                "completed_meetings": completed_meetings,
                "new_commitments": new_commitments,
                "completed_commitments": completed_commitments,
                "overdue_commitments": overdue_commitments,
                "total_action_items": total_actions,
                "completed_actions": completed_actions,
                "pending_actions": pending_actions,
                "overdue_actions": overdue_actions,
            },
            "important_decisions": important_decisions[:10],
            "unresolved_topics": unresolved_topics[:10],
            "upcoming_priorities": upcoming_priorities[:10],
            "frequent_topics": [
                {"topic": t, "count": c} for t, c in topic_freq
            ],
            "generated_at": datetime.utcnow().isoformat(),
        }

    async def _generate_narrative(
        self,
        total_meetings: int,
        important_decisions: List[Dict],
        new_commitments: int,
        completed_commitments: int,
        unresolved_topics: List[Dict],
        upcoming_priorities: List[Dict],
    ) -> str:
        """Generate AI narrative summary."""
        prompt = f"""Write a concise weekly meeting intelligence summary.

DATA:
- Total meetings: {total_meetings}
- Important decisions: {len(important_decisions)}
- New commitments: {new_commitments}
- Completed commitments: {completed_commitments}
- Unresolved topics: {len(unresolved_topics)}
- Upcoming priorities: {len(upcoming_priorities)}

KEY DECISIONS:
{chr(10).join([f"- {d['decision']} (from {d['meeting_title']})" for d in important_decisions[:5]])}

UNRESOLVED:
{chr(10).join([f"- {u['question']}" for u in unresolved_topics[:5]])}

PRIORITIES:
{chr(10).join([f"- {p['description']} (due: {p.get('deadline', 'soon')})" for p in upcoming_priorities[:5]])}

Write a 2-3 paragraph professional summary highlighting the most important developments, risks, and priorities. Be concise and actionable."""

        try:
            response = await gemini_service.model.generate_content_async(
                prompt,
                generation_config=gemini_service.GenerationConfig(temperature=0.4),
            )
            return response.text
        except Exception:
            return f"This week you had {total_meetings} meetings with {len(important_decisions)} important decisions. {new_commitments} new commitments were made and {completed_commitments} were completed. {len(unresolved_topics)} topics remain unresolved. Top priorities: {', '.join([p['description'] for p in upcoming_priorities[:3]])}."

    async def get_report(self, report_id: UUID) -> Optional[WeeklyReport]:
        """Get a report by ID."""
        return await self.db.get(WeeklyReport, report_id)

    async def list_reports(
        self, user_id: UUID, limit: int = 20
    ) -> List[WeeklyReport]:
        """List recent reports for a user."""
        result = await self.db.execute(
            select(WeeklyReport)
            .where(WeeklyReport.user_id == user_id)
            .order_by(WeeklyReport.period_start.desc())
            .limit(limit)
        )
        return result.scalars().all()

    async def auto_generate_for_user(self, user_id: UUID) -> Optional[WeeklyReport]:
        """Auto-generate report for the past week."""
        end = datetime.utcnow()
        start = end - timedelta(days=7)
        return await self.generate_report(user_id, start, end)


async def get_weekly_report_generator(db: AsyncSession = Depends(get_db)) -> WeeklyReportGenerator:
    return WeeklyReportGenerator(db)