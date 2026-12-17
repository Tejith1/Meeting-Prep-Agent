"""
Phase 6 Innovation 5: Commitment Change Detection

Detects and tracks changes to commitments across meetings.
"""

from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime, timedelta
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from app.db.base import get_db

from app.models.models import Commitment, CommitmentEvent, Meeting
from app.services.gemini_service import gemini_service


class CommitmentChangeDetector:
    """
    Independent service for detecting commitment changes.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def detect_changes(
        self,
        user_id: UUID,
        lookback_days: int = 365,
    ) -> Dict[str, Any]:
        """
        Detect all commitment changes for a user within the lookback period.
        """
        cutoff_date = datetime.utcnow() - timedelta(days=lookback_days)

        # Get all commitments with events
        result = await self.db.execute(
            select(Commitment).where(
                and_(
                    Commitment.user_id == user_id,
                    Commitment.created_at >= cutoff_date,
                )
            ).order_by(Commitment.created_at.asc())
        )
        commitments = result.scalars().all()

        changes = {
            "changed_deadlines": [],
            "changed_owners": [],
            "modified_requirements": [],
            "repeatedly_postponed": [],
            "conflicting_statements": [],
            "completed_after_deadline": [],
        }

        for c in commitments:
            # Get events for this commitment
            result = await self.db.execute(
                select(CommitmentEvent).where(
                    CommitmentEvent.commitment_id == str(c.id)
                ).order_by(CommitmentEvent.created_at.asc())
            )
            events = result.scalars().all()

            if not events:
                continue

            # Analyze events
            deadline_changes = [e for e in events if e.event_type == "deadline_changed"]
            owner_changes = [e for e in events if e.event_type == "owner_changed"]
            requirement_changes = [e for e in events if e.event_type == "description_changed"]
            status_changes = [e for e in events if e.event_type == "status_changed"]

            # Changed deadlines
            for e in deadline_changes:
                changes["changed_deadlines"].append({
                    "commitment_id": str(c.id),
                    "description": c.description,
                    "previous_deadline": e.previous_value.get("deadline") if e.previous_value else None,
                    "new_deadline": e.new_value.get("deadline") if e.new_value else None,
                    "source_meeting_id": str(e.source_meeting_id) if e.source_meeting_id else None,
                    "source_reference": e.source_reference,
                    "changed_at": e.created_at.isoformat(),
                })

            # Changed owners
            for e in owner_changes:
                changes["changed_owners"].append({
                    "commitment_id": str(c.id),
                    "description": c.description,
                    "previous_owner": e.previous_value.get("owner_id") if e.previous_value else None,
                    "new_owner": e.new_value.get("owner_id") if e.new_value else None,
                    "source_meeting_id": str(e.source_meeting_id) if e.source_meeting_id else None,
                    "changed_at": e.created_at.isoformat(),
                })

            # Modified requirements
            for e in requirement_changes:
                changes["modified_requirements"].append({
                    "commitment_id": str(c.id),
                    "previous": e.previous_value,
                    "new": e.new_value,
                    "source_meeting_id": str(e.source_meeting_id) if e.source_meeting_id else None,
                    "changed_at": e.created_at.isoformat(),
                })

            # Repeatedly postponed (3+ deadline changes)
            if len(deadline_changes) >= 3:
                changes["repeatedly_postponed"].append({
                    "commitment_id": str(c.id),
                    "description": c.description,
                    "change_count": len(deadline_changes),
                    "deadline_history": [
                        {
                            "deadline": e.new_value.get("deadline"),
                            "changed_at": e.created_at.isoformat(),
                        }
                        for e in deadline_changes
                    ],
                    "original_deadline": deadline_changes[0].previous_value.get("deadline") if deadline_changes[0].previous_value else None,
                    "current_deadline": c.deadline.isoformat() if c.deadline else None,
                })

            # Completed after deadline
            if c.status == "completed" and c.completed_at and c.deadline and c.completed_at > c.deadline:
                changes["completed_after_deadline"].append({
                    "commitment_id": str(c.id),
                    "description": c.description,
                    "deadline": c.deadline.isoformat(),
                    "completed_at": c.completed_at.isoformat(),
                    "days_late": (c.completed_at - c.deadline).days,
                })

        # Detect conflicting statements using AI
        changes["conflicting_statements"] = await self._detect_conflicts(commitments)

        return changes

    async def _detect_conflicts(
        self, commitments: List[Commitment]
    ) -> List[Dict[str, Any]]:
        """Use AI to detect contradictory commitments."""
        if len(commitments) < 2:
            return []

        # Group similar commitments
        conflicts = []

        # Simple text similarity check for now
        # In production, would use embeddings for better similarity
        for i, c1 in enumerate(commitments):
            for c2 in commitments[i+1:]:
                # Check if they're about the same topic
                if self._are_related(c1.description, c2.description):
                    # Check for contradictions
                    conflict = await self._check_contradiction(c1, c2)
                    if conflict:
                        conflicts.append(conflict)

        return conflicts

    def _are_related(self, desc1: str, desc2: str) -> bool:
        """Check if two descriptions are about the same topic."""
        words1 = set(desc1.lower().split())
        words2 = set(desc2.lower().split())
        common = words1 & words2
        # Require at least 2 significant common words
        significant = [w for w in common if len(w) > 4]
        return len(significant) >= 2

    async def _check_contradiction(
        self, c1: Commitment, c2: Commitment
    ) -> Optional[Dict[str, Any]]:
        """Check if two commitments contradict each other."""
        prompt = f"""Two commitments appear to be about the same topic. Check if they contain contradictory information.

COMMITMENT 1:
Description: {c1.description}
Status: {c1.status}
Deadline: {c1.deadline.isoformat() if c1.deadline else 'none'}
Owner: {c1.owner_id}

COMMITMENT 2:
Description: {c2.description}
Status: {c2.status}
Deadline: {c2.deadline.isoformat() if c2.deadline else 'none'}
Owner: {c2.owner_id}

Are these contradictory? For example:
- Same commitment with different deadlines
- Same commitment with different owners
- Mutually exclusive requirements

Return ONLY valid JSON:
{{
  "is_contradiction": true|false,
  "type": "deadline|owner|requirement|other",
  "explanation": "Why they contradict (or don't)",
  "severity": "high|medium|low"
}}"""

        try:
            response = await gemini_service.model.generate_content_async(
                prompt,
                generation_config=gemini_service.GenerationConfig(
                    response_mime_type="application/json",
                    temperature=0.3,
                )
            )
            import json
            result = json.loads(response.text)
            if result.get("is_contradiction"):
                return {
                    "commitment_1": {"id": str(c1.id), "description": c1.description},
                    "commitment_2": {"id": str(c2.id), "description": c2.description},
                    "type": result.get("type"),
                    "explanation": result.get("explanation"),
                    "severity": result.get("severity"),
                }
        except Exception:
            pass
        return None

    async def get_commitment_timeline(self, commitment_id: str) -> Dict[str, Any]:
        """Get the complete timeline of a commitment including all changes."""
        result = await self.db.execute(
            select(Commitment).where(Commitment.id == commitment_id)
        )
        commitment = result.scalar_one_or_none()
        if not commitment:
            raise ValueError("Commitment not found")

        result = await self.db.execute(
            select(CommitmentEvent).where(
                CommitmentEvent.commitment_id == commitment_id
            ).order_by(CommitmentEvent.created_at.asc())
        )
        events = result.scalars().all()

        timeline = {
            "commitment_id": str(commitment.id),
            "description": commitment.description,
            "current_status": commitment.status,
            "current_deadline": commitment.deadline.isoformat() if commitment.deadline else None,
            "created_at": commitment.created_at.isoformat(),
            "events": [],
        }

        for e in events:
            timeline["events"].append({
                "event_type": e.event_type,
                "previous_value": e.previous_value,
                "new_value": e.new_value,
                "source_meeting_id": str(e.source_meeting_id) if e.source_meeting_id else None,
                "source_reference": e.source_reference,
                "created_at": e.created_at.isoformat(),
            })

        return timeline


async def get_change_detector(db: AsyncSession = Depends(get_db)) -> CommitmentChangeDetector:
    return CommitmentChangeDetector(db)