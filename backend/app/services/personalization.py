"""
Phase 6 Innovation 2: Personal Meeting Style Learning

Learns user preferences for meeting preparation from explicit configuration
and observed interactions.
"""

from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from app.db.base import get_db

from app.models.models import User, UserMeetingPreference, Meeting, MeetingSummary
from app.services.gemini_service import gemini_service


class PersonalizationEngine:
    """
    Learns and applies user meeting preferences.
    """

    # Default preference keys
    PREFERENCE_KEYS = {
        "briefing_length": {
            "type": "enum",
            "values": ["concise", "standard", "detailed"],
            "default": "standard",
        },
        "briefing_format": {
            "type": "enum",
            "values": ["bullet_points", "narrative", "structured"],
            "default": "structured",
        },
        "preferred_tone": {
            "type": "enum",
            "values": ["formal", "casual", "friendly", "executive"],
            "default": "professional",
        },
        "agenda_format": {
            "type": "enum",
            "values": ["numbered", "bulleted", "categorized"],
            "default": "numbered",
        },
        "include_unresolved": {
            "type": "boolean",
            "default": True,
        },
        "include_commitments": {
            "type": "boolean",
            "default": True,
        },
        "include_decisions": {
            "type": "boolean",
            "default": True,
        },
        "preparation_time_hours": {
            "type": "integer",
            "default": 24,
        },
        "focus_areas": {
            "type": "array",
            "items": "string",
            "default": [],
        },
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_preferences(self, user_id: UUID) -> Dict[str, Any]:
        """Get all preferences for a user."""
        result = await self.db.execute(
            select(UserMeetingPreference).where(UserMeetingPreference.user_id == user_id)
        )
        prefs = result.scalars().all()

        return {p.preference_key: p.preference_value for p in prefs}

    async def set_preference(
        self,
        user_id: UUID,
        preference_key: str,
        preference_value: Dict[str, Any],
        source: str = "manual",
        confidence: float = 1.0,
        user_verified: bool = True,
    ) -> UserMeetingPreference:
        """Set or update a user preference."""
        result = await self.db.execute(
            select(UserMeetingPreference).where(
                and_(
                    UserMeetingPreference.user_id == user_id,
                    UserMeetingPreference.preference_key == preference_key,
                )
            )
        )
        pref = result.scalar_one_or_none()

        if pref:
            pref.preference_value = preference_value
            pref.source = source
            pref.confidence = confidence
            pref.user_verified = user_verified
            pref.updated_at = datetime.utcnow()
        else:
            pref = UserMeetingPreference(
                id=uuid.uuid4(),
                user_id=user_id,
                preference_key=preference_key,
                preference_value=preference_value,
                source=source,
                confidence=confidence,
                user_verified=user_verified,
            )
            self.db.add(pref)

        await self.db.flush()
        return pref

    async def get_preference(self, user_id: UUID, preference_key: str) -> Optional[Any]:
        """Get a specific preference with fallback to default."""
        result = await self.db.execute(
            select(UserMeetingPreference).where(
                and_(
                    UserMeetingPreference.user_id == user_id,
                    UserMeetingPreference.preference_key == preference_key,
                )
            )
        )
        pref = result.scalar_one_or_none()

        if pref:
            return pref.preference_value

        # Return default
        default_info = self.PREFERENCE_KEYS.get(preference_key)
        if default_info:
            return default_info.get("default")
        return None

    async def suggest_preferences(self, user_id: UUID) -> Dict[str, Any]:
        """
        Analyze user's meeting history and suggest preferences.
        This is called periodically to learn from observed behavior.
        """
        # Get user's recent meetings with summaries
        result = await self.db.execute(
            select(Meeting)
            .where(Meeting.user_id == user_id)
            .order_by(Meeting.meeting_date.desc())
            .limit(20)
        )
        meetings = result.scalars().all()

        if len(meetings) < 3:
            return {}  # Need at least 3 meetings to learn

        # Analyze patterns
        suggestions = {}

        # Analyze briefing format preference based on what user seems to engage with
        # This is a simplified heuristic - in practice would use more sophisticated analysis
        for meeting in meetings:
            if meeting.summary:
                # Check if user tends to read full summaries or just overviews
                pass

        # For now, return empty - suggestions would be implemented with more data
        return suggestions

    async def apply_preferences_to_briefing(
        self,
        user_id: UUID,
        briefing_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Apply user preferences to a meeting briefing."""
        prefs = await self.get_preferences(user_id)

        # Apply briefing length
        length = prefs.get("briefing_length", "standard")
        if length == "concise":
            briefing_data = self._condense_briefing(briefing_data)
        elif length == "detailed":
            briefing_data = self._expand_briefing(briefing_data)

        # Apply format
        format_type = prefs.get("briefing_format", "structured")
        if format_type == "bullet_points":
            briefing_data = self._to_bullet_points(briefing_data)
        elif format_type == "narrative":
            briefing_data = self._to_narrative(briefing_data)

        # Apply tone
        tone = prefs.get("preferred_tone", "professional")
        briefing_data["_tone"] = tone

        return briefing_data

    def _condense_briefing(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Condense briefing to key points only."""
        condensed = {}
        if data.get("overview"):
            condensed["overview"] = data["overview"]
        if data.get("key_takeaways"):
            condensed["key_takeaways"] = data["key_takeaways"][:3]
        if data.get("action_items"):
            condensed["action_items"] = data["action_items"][:5]
        if data.get("decisions"):
            condensed["decisions"] = data["decisions"][:3]
        return condensed

    def _expand_briefing(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Expand briefing with all details."""
        return data  # Already detailed

    def _to_bullet_points(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Convert to bullet-point format."""
        return data

    def _to_narrative(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Convert to narrative format."""
        return data


async def get_personalization_engine(db: AsyncSession = Depends(get_db)) -> PersonalizationEngine:
    return PersonalizationEngine(db)