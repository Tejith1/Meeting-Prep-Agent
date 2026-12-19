"""
Persistent in-app notification hub + real-time WebSocket push + optional SMTP email delivery.
Supports:
- Meeting invite notifications when a team head creates/updates a meeting
- Direct message forwarding from contact list to a contact's registered MeetMind account
- Task assignment notifications when tasks are classified or reassigned
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import smtplib
import threading
import uuid
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional, Set

from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Contact, Meeting, User

logger = logging.getLogger(__name__)

_DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data"))
_STORE_PATH = os.path.join(_DATA_DIR, "notifications.json")
_STORE_LOCK = threading.Lock()


def _load_store() -> List[Dict[str, Any]]:
    try:
        if not os.path.exists(_STORE_PATH):
            return []
        with open(_STORE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception as e:
        logger.warning(f"Failed to read notifications store: {e}")
        return []


def _save_store(items: List[Dict[str, Any]]) -> None:
    os.makedirs(_DATA_DIR, exist_ok=True)
    # Keep most recent 2000 notifications
    trimmed = items[-2000:]
    tmp_path = _STORE_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(trimmed, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, _STORE_PATH)


def try_send_email(to_email: Optional[str], subject: str, body: str) -> bool:
    """Attempt Gmail SMTP email delivery if configured in environment. Non-fatal."""
    if not to_email:
        return False
    email_user = os.getenv("EMAIL_USER")
    email_app_password = os.getenv("EMAIL_APP_PASSWORD")
    if not email_user or not email_app_password:
        return False
    email_host = os.getenv("EMAIL_HOST", "smtp.gmail.com")
    email_port = int(os.getenv("EMAIL_PORT", 587))
    try:
        msg = MIMEMultipart()
        msg["From"] = email_user
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))
        with smtplib.SMTP(email_host, email_port, timeout=10) as server:
            server.starttls()
            server.login(email_user, email_app_password)
            server.send_message(msg)
        logger.info(f"Sent email notification to {to_email}: {subject}")
        return True
    except Exception as e:
        logger.warning(f"Email delivery failed to {to_email}: {e}")
        return False


class NotificationHub:
    def __init__(self):
        self._subscribers: Dict[str, Set[WebSocket]] = {}

    def register(self, user_id: str, ws: WebSocket) -> None:
        self._subscribers.setdefault(str(user_id), set()).add(ws)

    def unregister(self, user_id: str, ws: WebSocket) -> None:
        uid = str(user_id)
        if uid in self._subscribers:
            self._subscribers[uid].discard(ws)
            if not self._subscribers[uid]:
                self._subscribers.pop(uid, None)

    async def push(self, user_id: str, payload: Dict[str, Any]) -> None:
        uid = str(user_id)
        clients = list(self._subscribers.get(uid, ()))
        if not clients:
            return
        dead: List[WebSocket] = []
        for ws in clients:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.unregister(uid, ws)

    async def create_notification(
        self,
        recipient_user_id: str,
        notif_type: str,
        title: str,
        message: str,
        link: Optional[str] = None,
        sender_user_id: Optional[str] = None,
        sender_name: Optional[str] = None,
        sender_email: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        notif: Dict[str, Any] = {
            "id": str(uuid.uuid4()),
            "recipient_user_id": str(recipient_user_id),
            "type": notif_type,  # meeting_invite | contact_message | task_assigned | live_transcript
            "title": title,
            "message": message,
            "link": link,
            "sender_user_id": str(sender_user_id) if sender_user_id else None,
            "sender_name": sender_name,
            "sender_email": sender_email,
            "metadata": metadata or {},
            "is_read": False,
            "created_at": datetime.utcnow().isoformat(),
        }
        with _STORE_LOCK:
            items = _load_store()
            items.append(notif)
            _save_store(items)

        await self.push(
            str(recipient_user_id),
            {"type": "notification", "notification": notif},
        )
        return notif

    def list_notifications(
        self, user_id: str, unread_only: bool = False, limit: int = 50
    ) -> List[Dict[str, Any]]:
        uid = str(user_id)
        with _STORE_LOCK:
            items = _load_store()
        mine = [n for n in items if n.get("recipient_user_id") == uid]
        if unread_only:
            mine = [n for n in mine if not n.get("is_read")]
        mine.sort(key=lambda x: x.get("created_at") or "", reverse=True)
        return mine[:limit]

    def list_contact_messages(
        self, user_id: str, contact_email: Optional[str], contact_id: str
    ) -> List[Dict[str, Any]]:
        uid = str(user_id)
        email_lower = (contact_email or "").strip().lower()
        with _STORE_LOCK:
            items = _load_store()
        matched = []
        for n in items:
            if n.get("type") != "contact_message":
                continue
            meta = n.get("metadata") or {}
            sent_by_me = n.get("sender_user_id") == uid and (
                meta.get("contact_id") == str(contact_id)
                or (email_lower and (meta.get("recipient_email") or "").lower() == email_lower)
            )
            received_from_contact = n.get("recipient_user_id") == uid and (
                email_lower and (n.get("sender_email") or "").lower() == email_lower
            )
            if sent_by_me or received_from_contact:
                matched.append({**n, "direction": "sent" if sent_by_me else "received"})
        matched.sort(key=lambda x: x.get("created_at") or "", reverse=False)
        return matched

    def unread_count(self, user_id: str) -> int:
        uid = str(user_id)
        with _STORE_LOCK:
            items = _load_store()
        return sum(1 for n in items if n.get("recipient_user_id") == uid and not n.get("is_read"))

    def mark_read(self, user_id: str, notif_id: str) -> Optional[Dict[str, Any]]:
        uid = str(user_id)
        with _STORE_LOCK:
            items = _load_store()
            found = None
            for n in items:
                if n.get("id") == str(notif_id) and n.get("recipient_user_id") == uid:
                    n["is_read"] = True
                    found = n
                    break
            if found:
                _save_store(items)
            return found

    def mark_all_read(self, user_id: str) -> int:
        uid = str(user_id)
        count = 0
        with _STORE_LOCK:
            items = _load_store()
            for n in items:
                if n.get("recipient_user_id") == uid and not n.get("is_read"):
                    n["is_read"] = True
                    count += 1
            if count:
                _save_store(items)
        return count

    def delete_notification(self, user_id: str, notif_id: str) -> bool:
        uid = str(user_id)
        with _STORE_LOCK:
            items = _load_store()
            new_items = [
                n for n in items if not (n.get("id") == str(notif_id) and n.get("recipient_user_id") == uid)
            ]
            if len(new_items) == len(items):
                return False
            _save_store(new_items)
            return True


notification_hub = NotificationHub()


async def find_user_by_email(db: AsyncSession, email: Optional[str]) -> Optional[User]:
    if not email or not email.strip():
        return None
    target = email.strip().lower()
    res = await db.execute(select(User))
    for u in res.scalars().all():
        if u.email and u.email.strip().lower() == target:
            return u
    return None


async def notify_meeting_participants(
    db: AsyncSession,
    meeting: Meeting,
    organizer: User,
    contacts: List[Contact],
    is_update: bool = False,
) -> List[Dict[str, Any]]:
    """Notify every selected contact holder whose email matches a registered MeetMind user."""
    if not contacts:
        return []

    users_res = await db.execute(select(User))
    users_by_email = {
        u.email.strip().lower(): u for u in users_res.scalars().all() if u.email
    }

    organizer_label = organizer.full_name or organizer.email
    when_str = meeting.meeting_date.strftime("%b %d, %Y at %I:%M %p") if meeting.meeting_date else "TBD"
    tz_str = f" ({meeting.timezone})" if meeting.timezone else ""
    action_word = "updated" if is_update else "invited you to"

    results: List[Dict[str, Any]] = []
    for c in contacts:
        email = (c.email or "").strip()
        recipient = users_by_email.get(email.lower()) if email else None
        delivered_in_app = False
        email_sent = False

        title = f"Meeting {'Update' if is_update else 'Invite'}: {meeting.title}"
        msg_lines = [f"{organizer_label} {action_word} \"{meeting.title}\" on {when_str}{tz_str}."]
        if meeting.platform:
            msg_lines.append(f"Platform: {meeting.platform}")
        if meeting.meeting_url:
            msg_lines.append(f"Join link: {meeting.meeting_url}")
        body = "\n".join(msg_lines)

        if recipient and str(recipient.id) != str(organizer.id):
            await notification_hub.create_notification(
                recipient_user_id=str(recipient.id),
                notif_type="meeting_invite",
                title=title,
                message=body,
                link=f"/meetings/{meeting.id}",
                sender_user_id=str(organizer.id),
                sender_name=organizer_label,
                sender_email=organizer.email,
                metadata={
                    "meeting_id": str(meeting.id),
                    "meeting_title": meeting.title,
                    "meeting_url": meeting.meeting_url,
                    "platform": meeting.platform,
                    "contact_id": str(c.id),
                },
            )
            delivered_in_app = True

        if email and email.lower() != (organizer.email or "").lower():
            email_sent = await asyncio.to_thread(try_send_email, email, title, body)

        results.append({
            "contact_id": str(c.id),
            "contact_name": c.full_name,
            "email": email or None,
            "has_account": recipient is not None,
            "delivered_in_app": delivered_in_app,
            "email_sent": email_sent,
        })

    return results


async def notify_task_assigned(
    db: AsyncSession,
    task_description: str,
    meeting: Meeting,
    assigner_user_id: str,
    contact: Optional[Contact],
    category: Optional[str] = None,
    deadline: Optional[datetime] = None,
    assigner_name: Optional[str] = None,
    assigner_email: Optional[str] = None,
) -> bool:
    if not contact or not contact.email:
        return False
    recipient = await find_user_by_email(db, contact.email)
    if not recipient or str(recipient.id) == str(assigner_user_id):
        return False

    cat_label = (category or "task").replace("_", " ").title()
    due_str = f" (Due {deadline.strftime('%b %d, %Y')})" if deadline else ""
    title = f"New Task Assigned: {cat_label}"
    body = f"From meeting \"{meeting.title}\": {task_description}{due_str}"
    await notification_hub.create_notification(
        recipient_user_id=str(recipient.id),
        notif_type="task_assigned",
        title=title,
        message=body,
        link=f"/meetings/{meeting.id}",
        sender_user_id=str(assigner_user_id),
        sender_name=assigner_name,
        sender_email=assigner_email,
        metadata={
            "meeting_id": str(meeting.id),
            "category": category or "other",
            "contact_id": str(contact.id),
        },
    )
    return True
