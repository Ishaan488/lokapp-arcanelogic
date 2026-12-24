"""In-app notifications endpoints (`/api/v1/notifications`, FR-09)."""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.notification import Notification
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.notification import NotificationListOut, NotificationOut

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get(
    "",
    response_model=NotificationListOut,
    summary="List the logged-in user's notifications & unread count (FR-09.6)",
)
def list_my_notifications(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    unread_only: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> NotificationListOut:
    unread_count = (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.recipient_id == current_user.id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )

    stmt = select(Notification).where(Notification.recipient_id == current_user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc()).limit(limit)

    items = list(db.scalars(stmt).all())
    return NotificationListOut(
        unread_count=int(unread_count),
        items=[NotificationOut.model_validate(n) for n in items],
    )


# Declared BEFORE `/{notification_id}/read` so FastAPI matches `/read-all` literally.
@router.post(
    "/read-all",
    response_model=MessageResponse,
    summary="Mark all of the logged-in user's unread notifications as read",
)
def mark_all_notifications_read(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    now = datetime.now(UTC)
    db.execute(
        update(Notification)
        .where(
            Notification.recipient_id == current_user.id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True, read_at=now)
    )
    db.commit()
    return MessageResponse(message="All notifications marked as read.")


@router.post(
    "/{notification_id}/read",
    response_model=NotificationOut,
    summary="Mark a single notification as read (owner only)",
)
def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> NotificationOut:
    notification = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.recipient_id == current_user.id,
        )
    )
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )

    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.now(UTC)
        db.add(notification)
        db.commit()
        db.refresh(notification)

    return NotificationOut.model_validate(notification)
