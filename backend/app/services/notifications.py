"""Event-driven in-app & email notification service (v0.2 — FR-09)."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import NotificationKind, UserRole
from app.models.notification import Notification
from app.models.user import User
from app.services.email_sender import get_email_adapter


def queue_notification(
    db: Session,
    *,
    recipient: User,
    kind: NotificationKind,
    title: str,
    message: str,
    complaint_id: uuid.UUID | None = None,
) -> tuple[Notification, str]:
    """Queue a Notification row in the current DB transaction and return `(notif, email)`."""
    notification = Notification(
        recipient_id=recipient.id,
        complaint_id=complaint_id,
        kind=kind,
        title=title[:200],
        message=message,
        is_read=False,
        email_sent=False,
    )
    db.add(notification)
    return (notification, recipient.email)


def notify_department_supervisors(
    db: Session,
    *,
    department_id: uuid.UUID,
    kind: NotificationKind,
    title: str,
    message: str,
    complaint_id: uuid.UUID,
) -> list[tuple[Notification, str]]:
    """Queue notifications for all active supervisors of a specific department."""
    supervisors = db.scalars(
        select(User).where(
            User.role == UserRole.DEPARTMENT_SUPERVISOR,
            User.department_id == department_id,
            User.is_active.is_(True),
        )
    ).all()
    return [
        queue_notification(
            db,
            recipient=sup,
            kind=kind,
            title=title,
            message=message,
            complaint_id=complaint_id,
        )
        for sup in supervisors
    ]


def notify_higher_officials_and_admins(
    db: Session,
    *,
    kind: NotificationKind,
    title: str,
    message: str,
    complaint_id: uuid.UUID,
) -> list[tuple[Notification, str]]:
    """Queue notifications for active Higher Officials and Municipal Admins."""
    recipients = db.scalars(
        select(User).where(
            User.role.in_((UserRole.HIGHER_OFFICIAL, UserRole.MUNICIPAL_ADMIN)),
            User.is_active.is_(True),
        )
    ).all()
    return [
        queue_notification(
            db,
            recipient=user,
            kind=kind,
            title=title,
            message=message,
            complaint_id=complaint_id,
        )
        for user in recipients
    ]


def deliver_emails_for_notifications(
    db: Session,
    queued: list[tuple[Notification, str]],
) -> None:
    """Dispatch emails AFTER the primary DB transaction has committed safely."""
    if not queued:
        return

    adapter = get_email_adapter()
    any_updated = False
    for notification, email in queued:
        if not email:
            continue
        if adapter.send_email(email, notification.title, notification.message):
            notification.email_sent = True
            db.add(notification)
            any_updated = True

    if any_updated:
        db.commit()
