"""
Notifications & Contact-to-Account Message Forwarding API.

Endpoints:
GET    /api/notifications                       - List current user's notifications + unread count
POST   /api/notifications/{id}/read             - Mark single notification read
POST   /api/notifications/read-all              - Mark all notifications read
DELETE /api/notifications/{id}                  - Delete notification
GET    /api/contacts/{id}/account-status        - Check if contact's email matches a MeetMind user
POST   /api/contacts/{id}/message               - Forward a message to that contact's account (+ optional email)
GET    /api/contacts/{id}/messages              - Message history with that contact
"""

import asyncio
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.db.base import get_db
from app.models.models import Contact, User
from app.services.notification_hub import (
    find_user_by_email,
    notification_hub,
    try_send_email,
)

router = APIRouter(tags=["notifications"])


class ContactMessageRequest(BaseModel):
    subject: Optional[str] = Field(None, max_length=200)
    message: str = Field(..., min_length=1, max_length=4000)


@router.get("/api/notifications")
async def get_notifications(
    unread_only: bool = Query(False),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
):
    items = notification_hub.list_notifications(
        user_id=str(current_user.id),
        unread_only=unread_only,
        limit=limit,
    )
    unread = notification_hub.unread_count(str(current_user.id))
    return {"notifications": items, "unread_count": unread}


@router.post("/api/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    current_user: User = Depends(get_current_user),
):
    updated = notification_hub.mark_read(str(current_user.id), notification_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"notification": updated, "unread_count": notification_hub.unread_count(str(current_user.id))}


@router.post("/api/notifications/read-all")
async def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
):
    count = notification_hub.mark_all_read(str(current_user.id))
    return {"marked_read": count, "unread_count": 0}


@router.delete("/api/notifications/{notification_id}", status_code=204)
async def delete_notification(
    notification_id: str,
    current_user: User = Depends(get_current_user),
):
    deleted = notification_hub.delete_notification(str(current_user.id), notification_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Notification not found")


@router.get("/api/contacts/{contact_id}/account-status")
async def get_contact_account_status(
    contact_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(Contact).where(and_(Contact.id == contact_id, Contact.user_id == current_user.id))
    )
    contact = res.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    account = await find_user_by_email(db, contact.email)
    return {
        "contact_id": str(contact.id),
        "email": contact.email,
        "has_account": account is not None,
        "account_name": account.full_name if account else None,
        "account_user_id": str(account.id) if account else None,
    }


@router.get("/api/contacts/{contact_id}/messages")
async def get_contact_messages(
    contact_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(Contact).where(and_(Contact.id == contact_id, Contact.user_id == current_user.id))
    )
    contact = res.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    messages = notification_hub.list_contact_messages(
        user_id=str(current_user.id),
        contact_email=contact.email,
        contact_id=str(contact.id),
    )
    return {"messages": messages}


@router.post("/api/contacts/{contact_id}/message")
async def send_contact_message(
    contact_id: UUID,
    payload: ContactMessageRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Forward a direct message from your contact list to that contact's MeetMind account (and email if SMTP configured)."""
    res = await db.execute(
        select(Contact).where(and_(Contact.id == contact_id, Contact.user_id == current_user.id))
    )
    contact = res.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    sender_name = current_user.full_name or current_user.email
    subject = (payload.subject or f"Message from {sender_name}").strip()
    body = payload.message.strip()

    recipient = await find_user_by_email(db, contact.email)
    delivered_in_app = False
    notif = None

    if recipient:
        notif = await notification_hub.create_notification(
            recipient_user_id=str(recipient.id),
            notif_type="contact_message",
            title=subject,
            message=body,
            link="/contacts",
            sender_user_id=str(current_user.id),
            sender_name=sender_name,
            sender_email=current_user.email,
            metadata={
                "contact_id": str(contact.id),
                "contact_name": contact.full_name,
                "recipient_email": contact.email,
            },
        )
        delivered_in_app = True

    email_sent = False
    if contact.email:
        email_body = f"From: {sender_name} ({current_user.email})\n\n{body}"
        email_sent = await asyncio.to_thread(try_send_email, contact.email, subject, email_body)

    if not delivered_in_app and not email_sent:
        detail = (
            f"No MeetMind account found for {contact.email or 'this contact'}, and SMTP email is not configured on the server."
            if contact.email
            else "This contact has no email address to forward messages to."
        )
        return {
            "success": False,
            "delivered_in_app": False,
            "email_sent": False,
            "has_account": recipient is not None,
            "recipient_email": contact.email,
            "detail": detail,
        }

    return {
        "success": True,
        "delivered_in_app": delivered_in_app,
        "email_sent": email_sent,
        "has_account": recipient is not None,
        "recipient_email": contact.email,
        "notification": notif,
    }
