"""
Phase 3: Notification Service

Sends notifications about upcoming deadlines, missed commitments, etc.
"""

from datetime import datetime, timedelta, date
from typing import List, Protocol, Optional
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import logging

from backend.commitment_models import Commitment, CommitmentStatus, CommitmentNotification
from backend.commitment_service import CommitmentStorage


logger = logging.getLogger(__name__)


class NotificationTransport(Protocol):
    """Transport for sending notifications."""

    def send_email(self, to: str, subject: str, body: str) -> bool:
        ...

    def send_push(self, user_id: str, title: str, message: str) -> bool:
        ...


class InMemoryNotificationTransport:
    """Stub notification transport for development."""

    def __init__(self):
        self.sent_notifications: List[dict] = []

    def send_email(self, to: str, subject: str, body: str) -> bool:
        self.sent_notifications.append({
            'type': 'email',
            'to': to,
            'subject': subject,
            'body': body,
            'timestamp': datetime.utcnow().isoformat()
        })
        logger.info(f"[EMAIL] to={to}, subject={subject}")
        return True

    def send_push(self, user_id: str, title: str, message: str) -> bool:
        self.sent_notifications.append({
            'type': 'push',
            'user_id': user_id,
            'title': title,
            'message': message,
            'timestamp': datetime.utcnow().isoformat()
        })
        logger.info(f"[PUSH] user={user_id}, title={title}")
        return True


class GmailSMTPTransport:
    """Gmail SMTP transport for sending actual emails."""

    def __init__(self):
        self.sent_notifications: List[dict] = []
        self.email_host = os.getenv('EMAIL_HOST', 'smtp.gmail.com')
        self.email_port = int(os.getenv('EMAIL_PORT', 587))
        self.email_user = os.getenv('EMAIL_USER')
        self.email_app_password = os.getenv('EMAIL_APP_PASSWORD')

    def send_email(self, to: str, subject: str, body: str) -> bool:
        if not self.email_user or not self.email_app_password:
            logger.warning("Email credentials not configured - email not sent")
            return False

        try:
            msg = MIMEMultipart()
            msg['From'] = self.email_user
            msg['To'] = to
            msg['Subject'] = subject

            msg.attach(MIMEText(body, 'plain'))

            with smtplib.SMTP(self.email_host, self.email_port) as server:
                server.starttls()
                server.login(self.email_user, self.email_app_password)
                server.send_message(msg)

            self.sent_notifications.append({
                'type': 'email',
                'to': to,
                'subject': subject,
                'body': body,
                'timestamp': datetime.utcnow().isoformat()
            })
            logger.info(f"[EMAIL SENT] to={to}, subject={subject}")
            return True
        except Exception as e:
            logger.error(f"Failed to send email to {to}: {e}")
            return False

    def send_push(self, user_id: str, title: str, message: str) -> bool:
        logger.info(f"[PUSH] user={user_id}, title={title}")
        return True


class NotificationService:
    """
    Service for monitoring commitments and sending notifications.
    """

    def __init__(
        self,
        storage: CommitmentStorage,
        transport: Optional[NotificationTransport] = None
    ):
        self.storage = storage
        self.transport = transport or InMemoryNotificationTransport()
        self._notification_history: List[CommitmentNotification] = []

    def check_and_notify(self, user_email: str) -> List[CommitmentNotification]:
        """
        Check all active commitments and send relevant notifications.
        Returns list of sent notifications.
        """
        sent = []

        # Get all active commitments
        all_commitments = [
            c for c in self.storage.find_commitments_by_status(CommitmentStatus.ACTIVE)
        ]

        today = date.today()

        for commitment in all_commitments:
            notification = self._evaluate_commitment(commitment, today)
            if notification:
                self._dispatch(notification, user_email, commitment.contact_id)
                self._notification_history.append(notification)
                sent.append(notification)

        return sent

    def _evaluate_commitment(
        self,
        commitment: Commitment,
        today: date
    ) -> Optional[CommitmentNotification]:
        """Evaluate if a commitment warrants a notification."""
        if not commitment.deadline:
            return None

        days_until = (commitment.deadline - today).days

        # Missed commitment
        if days_until < 0:
            return CommitmentNotification(
                commitment_id=commitment.id,
                notification_type='missed',
                message=f"⚠️ Missed deadline: '{commitment.description}' was due {abs(days_until)} days ago",
                channel='email'
            )

        # Due today
        if days_until == 0:
            return CommitmentNotification(
                commitment_id=commitment.id,
                notification_type='due_today',
                message=f"📅 Due today: '{commitment.description}'",
                channel='email'
            )

        # Due within 24 hours
        if days_until == 1:
            return CommitmentNotification(
                commitment_id=commitment.id,
                notification_type='due_soon',
                message=f"⏰ Reminder: '{commitment.description}' is due tomorrow",
                channel='email'
            )

        # Due within 3 days
        if days_until <= 3:
            return CommitmentNotification(
                commitment_id=commitment.id,
                notification_type='due_soon',
                message=f"📅 Upcoming: '{commitment.description}' due in {days_until} days",
                channel='email'
            )

        return None

    def _dispatch(
        self,
        notification: CommitmentNotification,
        user_email: str,
        contact_id: str
    ):
        """Send notification via appropriate transport."""
        if notification.channel == 'email':
            subject_map = {
                'missed': '❌ Action Required: Missed Commitment',
                'due_today': '📅 Reminder: Commitment Due Today',
                'due_soon': '⏰ Upcoming Commitment Deadline',
                'new_commitment': '📝 New Commitment Created'
            }
            subject = subject_map.get(notification.notification_type, 'Commitment Update')
            self.transport.send_email(user_email, subject, notification.message)
        else:
            self.transport.send_push(contact_id, 'Commitment Update', notification.message)

    def get_user_history(self, limit: int = 50, notification_type: Optional[str] = None) -> List[CommitmentNotification]:
        """Get user's notification history."""
        history = self._notification_history
        if notification_type:
            history = [n for n in history if n.notification_type == notification_type]
        return history[-limit:]


# Global notification service
_notification_service: Optional[NotificationService] = None


def get_notification_service(
    storage: CommitmentStorage = None
) -> NotificationService:
    global _notification_service
    if _notification_service is None:
        _notification_service = NotificationService(
            storage=storage or InMemoryCommitmentStorage(),
            transport=InMemoryNotificationTransport()
        )
    return _notification_service


# Import for the default storage
from backend.commitment_service import InMemoryCommitmentStorage


class ScheduledNotificationChecker:
    """
    Class that can be called by a scheduler to check notifications.
    Used by Phase 4 to integrate with crontab or similar.
    """

    def __init__(self, notification_service: NotificationService):
        self.service = notification_service

    async def daily_check(self, user_email: str):
        """Run daily check for all users. To be called by scheduler."""
        return self.service.check_and_notify(user_email)

    async def pre_meeting_check(self, meeting_id: str, participants: List[str]):
        """
        Run before meetings to check relevant commitments.
        """
        # Get commitments for all participants
        # This integrates with Phase 4 calendar features
        pass