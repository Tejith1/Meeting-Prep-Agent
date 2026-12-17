"""
Phase 6: Relationship Intelligence API

Endpoints:
GET /api/contacts/{contact_id}/insights
GET /api/contacts/{contact_id}/unresolved-topics
"""

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, Contact
from app.schemas.schemas import ContactInsightResponse
from app.services.relationship_intelligence import RelationshipIntelligence, get_relationship_intelligence

router = APIRouter(prefix="/api/contacts", tags=["relationship-intelligence"])


@router.get("/{contact_id}/insights", response_model=dict)
async def get_contact_insights(
    contact_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    ri: RelationshipIntelligence = Depends(get_relationship_intelligence),
):
    """Get relationship intelligence insights for a contact."""
    # Verify contact ownership
    result = await db.execute(
        select(Contact).where(
            and_(Contact.id == contact_id, Contact.user_id == current_user.id)
        )
    )
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    insights = await ri.generate_insights(contact_id, current_user.id)
    return insights


@router.get("/{contact_id}/unresolved-topics", response_model=dict)
async def get_unresolved_topics(
    contact_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    ri: RelationshipIntelligence = Depends(get_relationship_intelligence),
):
    """Get unresolved topics for a contact."""
    # Verify contact ownership
    result = await db.execute(
        select(Contact).where(
            and_(Contact.id == contact_id, Contact.user_id == current_user.id)
        )
    )
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    insights = await ri.generate_insights(contact_id, current_user.id)
    return {
        "contact_id": str(contact_id),
        "contact_name": contact.full_name,
        "unresolved_topics": insights.get("unresolved_topics", []),
    }