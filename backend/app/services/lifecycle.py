"""Operational lifecycle, assignment, rejection, resolution & reopen service.

Covers:
- `FR-04.1`–`FR-04.6`, `BR-05`: Department queues, staff workloads, assign/reassign with
  append-only `complaint_assignments` history.
- `FR-05.1`–`FR-05.5`, `FR-05.8`, `FR-05.9`, `BR-03`, `BR-04`, `BR-09`: Strict 7-state
  lifecycle transitions and mandatory rejection/reopen explanations written atomically
  to `complaint_events`.
- `FR-06.1`–`FR-06.6`: Resolution notes, optional evidence photograph, `resolved_at`
  timestamp, and full preserved history when a citizen reopens an unresolved issue.
"""

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.complaint import (
    Complaint,
    ComplaintAssignment,
    ComplaintEvent,
    ComplaintMedia,
)
from app.models.enums import (
    ComplaintEventType,
    ComplaintStatus,
    MediaKind,
    NotificationKind,
    UserRole,
)
from app.models.user import User
from app.schemas.category import CategoryBriefOut
from app.schemas.complaint import (
    ActorBriefOut,
    CitizenReporterBriefOut,
    ComplaintAssignmentOut,
    ComplaintEventStaffOut,
    ComplaintMediaOut,
    StaffComplaintDetailOut,
    StaffComplaintSummaryOut,
)
from app.schemas.department import DepartmentBriefOut
from app.schemas.sla import ComplaintEscalationOut
from app.services.complaints import get_citizen_complaint_for_owner
from app.services.notifications import (
    deliver_emails_for_notifications,
    notify_department_supervisors,
    queue_notification,
)
from app.services.sla import apply_sla_to_complaint, compute_complaint_sla_info
from app.services.storage import BaseStorageAdapter, StoredMediaFile

# Direct status updates allowed via `POST /staff/complaints/{identifier}/status`.
# `ASSIGNED`, `REJECTED`, `RESOLVED`, and `REOPENED` have dedicated endpoints
# so each action enforces its own required payload and role guardrails.
ALLOWED_DIRECT_TRANSITIONS: dict[ComplaintStatus, set[ComplaintStatus]] = {
    ComplaintStatus.SUBMITTED: {ComplaintStatus.UNDER_REVIEW},
    ComplaintStatus.REOPENED: {
        ComplaintStatus.UNDER_REVIEW,
        ComplaintStatus.IN_PROGRESS,
    },
    ComplaintStatus.UNDER_REVIEW: {ComplaintStatus.IN_PROGRESS},
    ComplaintStatus.ASSIGNED: {ComplaintStatus.IN_PROGRESS},
}

REJECTABLE_STATUSES: set[ComplaintStatus] = {
    ComplaintStatus.SUBMITTED,
    ComplaintStatus.UNDER_REVIEW,
    ComplaintStatus.ASSIGNED,
    ComplaintStatus.IN_PROGRESS,
    ComplaintStatus.REOPENED,
}


def _apply_identifier_filter(stmt, identifier: str):
    cleaned = identifier.strip()
    try:
        complaint_uuid = uuid.UUID(cleaned)
        return stmt.where(Complaint.id == complaint_uuid)
    except ValueError:
        return stmt.where(Complaint.tracking_code == cleaned.upper())


def _staff_detail_query():
    return (
        select(Complaint)
        .options(
            joinedload(Complaint.category),
            joinedload(Complaint.department),
            joinedload(Complaint.sla_rule),
            joinedload(Complaint.citizen),
            joinedload(Complaint.assigned_staff),
            selectinload(Complaint.media_items),
            selectinload(Complaint.assignments).joinedload(ComplaintAssignment.assigned_to),
            selectinload(Complaint.assignments).joinedload(ComplaintAssignment.assigned_by),
            selectinload(Complaint.events).joinedload(ComplaintEvent.actor),
            selectinload(Complaint.escalations),
        )
        .execution_options(populate_existing=True)
    )


def get_complaint_for_municipal_user(
    db: Session,
    identifier: str,
    actor: User,
) -> Complaint:
    """Load a complaint by UUID or tracking code and enforce department boundaries."""
    stmt = _apply_identifier_filter(_staff_detail_query(), identifier)
    complaint = db.scalar(stmt)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )

    if (
        actor.role in {UserRole.MUNICIPAL_STAFF, UserRole.DEPARTMENT_SUPERVISOR}
        and actor.department_id != complaint.department_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This complaint belongs to another municipal department.",
        )

    return complaint


def list_municipal_complaints(
    *,
    db: Session,
    actor: User,
    department_id: uuid.UUID | None = None,
    status_filter: ComplaintStatus | None = None,
    category_id: uuid.UUID | None = None,
    assigned_to_me: bool = False,
    unassigned_only: bool = False,
    assigned_staff_id: uuid.UUID | None = None,
) -> list[Complaint]:
    """List department queue or staff workload respecting department isolation."""
    stmt = select(Complaint).options(
        joinedload(Complaint.category),
        joinedload(Complaint.department),
        joinedload(Complaint.sla_rule),
        joinedload(Complaint.assigned_staff),
        selectinload(Complaint.media_items),
    )

    if actor.role in {UserRole.MUNICIPAL_STAFF, UserRole.DEPARTMENT_SUPERVISOR}:
        if actor.department_id is None:
            return []
        stmt = stmt.where(Complaint.department_id == actor.department_id)
    elif department_id is not None:
        stmt = stmt.where(Complaint.department_id == department_id)

    if status_filter is not None:
        stmt = stmt.where(Complaint.status == status_filter)
    if category_id is not None:
        stmt = stmt.where(Complaint.category_id == category_id)
    if assigned_to_me:
        stmt = stmt.where(Complaint.assigned_staff_id == actor.id)
    elif unassigned_only:
        stmt = stmt.where(Complaint.assigned_staff_id.is_(None))
    elif assigned_staff_id is not None:
        stmt = stmt.where(Complaint.assigned_staff_id == assigned_staff_id)

    stmt = stmt.order_by(Complaint.created_at.desc())
    return list(db.scalars(stmt).all())


def assign_complaint_to_staff(
    *,
    db: Session,
    identifier: str,
    actor: User,
    staff_id: uuid.UUID,
    note: str | None,
) -> Complaint:
    """Assign or reassign a complaint to active staff in the same department (FR-04.2–FR-04.4)."""
    complaint = get_complaint_for_municipal_user(db, identifier, actor)

    if complaint.status in {ComplaintStatus.RESOLVED, ComplaintStatus.REJECTED}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot assign staff while complaint status is {complaint.status.value}.",
        )

    staff = db.scalar(select(User).where(User.id == staff_id))
    if (
        staff is None
        or not staff.is_active
        or staff.role != UserRole.MUNICIPAL_STAFF
        or staff.department_id != complaint.department_id
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Target user must be an active municipal staff member in the "
                "complaint's assigned department."
            ),
        )

    if complaint.assigned_staff_id == staff.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Complaint is already assigned to this staff member.",
        )

    is_reassignment = complaint.assigned_staff_id is not None or len(complaint.assignments) > 0
    old_status = complaint.status

    complaint.assigned_staff_id = staff.id
    complaint.status = ComplaintStatus.ASSIGNED
    if complaint.first_responded_at is None:
        complaint.first_responded_at = datetime.now(UTC)

    db.add(
        ComplaintAssignment(
            complaint_id=complaint.id,
            assigned_to_id=staff.id,
            assigned_by_id=actor.id,
            note=note,
        )
    )
    db.add(
        ComplaintEvent(
            complaint_id=complaint.id,
            actor_id=actor.id,
            event_type=(
                ComplaintEventType.STAFF_REASSIGNED
                if is_reassignment
                else ComplaintEventType.STAFF_ASSIGNED
            ),
            from_status=old_status,
            to_status=ComplaintStatus.ASSIGNED,
            comment=note
            or (
                "Complaint reassigned to department staff."
                if is_reassignment
                else "Complaint assigned to department staff."
            ),
            is_public=True,
        )
    )

    queued = [
        queue_notification(
            db,
            recipient=staff,
            kind=NotificationKind.STAFF_ASSIGNED,
            title=f"New Assignment: {complaint.tracking_code}",
            message=(
                f"You have been assigned complaint {complaint.tracking_code} "
                f"('{complaint.title}')."
                + (f" Note: {note}" if note else "")
            ),
            complaint_id=complaint.id,
        ),
        queue_notification(
            db,
            recipient=complaint.citizen,
            kind=NotificationKind.STATUS_UPDATED,
            title=f"Complaint Assigned: {complaint.tracking_code}",
            message=(
                f"Your complaint '{complaint.title}' has been assigned to a staff member "
                f"in {complaint.department.name}."
            ),
            complaint_id=complaint.id,
        ),
    ]

    db.commit()
    deliver_emails_for_notifications(db, queued)
    return get_complaint_for_municipal_user(db, str(complaint.id), actor)


def transition_complaint_status(
    *,
    db: Session,
    identifier: str,
    actor: User,
    to_status: ComplaintStatus,
    comment: str | None,
) -> Complaint:
    """Apply validated direct lifecycle transition (`UNDER_REVIEW`, `IN_PROGRESS`) (FR-05.3)."""
    if to_status == ComplaintStatus.ASSIGNED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use the /assign endpoint to assign a complaint to a staff member.",
        )
    if to_status == ComplaintStatus.REJECTED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use the /reject endpoint with a mandatory rejection reason.",
        )
    if to_status == ComplaintStatus.RESOLVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use the /resolve endpoint to submit resolution details and evidence.",
        )
    if to_status == ComplaintStatus.REOPENED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only the reporting citizen can reopen a resolved complaint.",
        )

    complaint = get_complaint_for_municipal_user(db, identifier, actor)
    allowed_next = ALLOWED_DIRECT_TRANSITIONS.get(complaint.status, set())
    if to_status not in allowed_next:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Invalid status transition from {complaint.status.value} "
                f"to {to_status.value}."
            ),
        )

    if actor.role == UserRole.MUNICIPAL_STAFF:
        if complaint.assigned_staff_id is not None and complaint.assigned_staff_id != actor.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This complaint is assigned to another staff member.",
            )
        if to_status == ComplaintStatus.IN_PROGRESS and complaint.assigned_staff_id != actor.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="A complaint must be assigned to you before you can move it to IN_PROGRESS.",
            )

    old_status = complaint.status
    complaint.status = to_status
    if complaint.first_responded_at is None:
        complaint.first_responded_at = datetime.now(UTC)

    db.add(
        ComplaintEvent(
            complaint_id=complaint.id,
            actor_id=actor.id,
            event_type=ComplaintEventType.STATUS_CHANGED,
            from_status=old_status,
            to_status=to_status,
            comment=comment or f"Status updated to {to_status.value}.",
            is_public=True,
        )
    )
    queued = [
        queue_notification(
            db,
            recipient=complaint.citizen,
            kind=NotificationKind.STATUS_UPDATED,
            title=f"Status Updated: {complaint.tracking_code}",
            message=(
                f"Your complaint '{complaint.title}' moved from {old_status.value} "
                f"to {to_status.value}."
                + (f" Note: {comment}" if comment else "")
            ),
            complaint_id=complaint.id,
        )
    ]
    db.commit()
    deliver_emails_for_notifications(db, queued)
    return get_complaint_for_municipal_user(db, str(complaint.id), actor)


def reject_complaint(
    *,
    db: Session,
    identifier: str,
    actor: User,
    reason: str,
) -> Complaint:
    """Reject a complaint with a mandatory explanation (FR-05.8, BR-09)."""
    complaint = get_complaint_for_municipal_user(db, identifier, actor)

    if complaint.status not in REJECTABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reject a complaint while its status is {complaint.status.value}.",
        )

    old_status = complaint.status
    complaint.status = ComplaintStatus.REJECTED
    complaint.rejection_reason = reason
    if complaint.first_responded_at is None:
        complaint.first_responded_at = datetime.now(UTC)

    db.add(
        ComplaintEvent(
            complaint_id=complaint.id,
            actor_id=actor.id,
            event_type=ComplaintEventType.COMPLAINT_REJECTED,
            from_status=old_status,
            to_status=ComplaintStatus.REJECTED,
            comment=reason,
            is_public=True,
        )
    )
    queued = [
        queue_notification(
            db,
            recipient=complaint.citizen,
            kind=NotificationKind.COMPLAINT_REJECTED,
            title=f"Complaint Rejected: {complaint.tracking_code}",
            message=(
                f"Your complaint '{complaint.title}' was rejected. Reason: {reason}"
            ),
            complaint_id=complaint.id,
        )
    ]
    db.commit()
    deliver_emails_for_notifications(db, queued)
    return get_complaint_for_municipal_user(db, str(complaint.id), actor)


def resolve_complaint(
    *,
    db: Session,
    identifier: str,
    actor: User,
    resolution_notes: str,
    evidence_photo: UploadFile | None,
    storage: BaseStorageAdapter,
) -> Complaint:
    """Record resolution notes, optional evidence photo, timestamp, and event (FR-06)."""
    clean_notes = resolution_notes.strip()
    if len(clean_notes) < 10 or len(clean_notes) > 5000:
        raise HTTPException(
            status_code=422,
            detail="Resolution notes must be between 10 and 5000 non-space characters.",
        )

    complaint = get_complaint_for_municipal_user(db, identifier, actor)

    if complaint.status != ComplaintStatus.IN_PROGRESS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Complaint must be IN_PROGRESS before it can be marked RESOLVED "
                f"(current status: {complaint.status.value})."
            ),
        )

    if actor.role == UserRole.MUNICIPAL_STAFF and complaint.assigned_staff_id != actor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the assigned staff member (or a department supervisor) can resolve this complaint.",
        )

    stored_photo: StoredMediaFile | None = None
    if evidence_photo is not None and evidence_photo.filename:
        stored_photo = storage.save_image(evidence_photo, subfolder="resolutions")

    try:
        complaint.status = ComplaintStatus.RESOLVED
        complaint.resolution_notes = clean_notes
        complaint.resolved_at = datetime.now(UTC)
        complaint.rejection_reason = None
        if complaint.first_responded_at is None:
            complaint.first_responded_at = complaint.resolved_at

        if stored_photo is not None:
            db.add(
                ComplaintMedia(
                    complaint_id=complaint.id,
                    uploaded_by_id=actor.id,
                    media_kind=MediaKind.RESOLUTION_EVIDENCE,
                    storage_provider=stored_photo.storage_provider,
                    storage_key=stored_photo.storage_key,
                    file_url=stored_photo.file_url,
                    mime_type=stored_photo.mime_type,
                    file_size_bytes=stored_photo.file_size_bytes,
                )
            )

        db.add(
            ComplaintEvent(
                complaint_id=complaint.id,
                actor_id=actor.id,
                event_type=ComplaintEventType.RESOLUTION_SUBMITTED,
                from_status=ComplaintStatus.IN_PROGRESS,
                to_status=ComplaintStatus.RESOLVED,
                comment=clean_notes,
                is_public=True,
            )
        )
        queued = [
            queue_notification(
                db,
                recipient=complaint.citizen,
                kind=NotificationKind.COMPLAINT_RESOLVED,
                title=f"Complaint Resolved: {complaint.tracking_code}",
                message=(
                    f"Your complaint '{complaint.title}' has been marked RESOLVED. "
                    f"Notes: {clean_notes}"
                ),
                complaint_id=complaint.id,
            )
        ]
        db.commit()
    except Exception:
        db.rollback()
        if stored_photo is not None:
            storage.delete_file(stored_photo.storage_key)
        raise

    deliver_emails_for_notifications(db, queued)
    return get_complaint_for_municipal_user(db, str(complaint.id), actor)


def reopen_citizen_complaint(
    *,
    db: Session,
    citizen: User,
    identifier: str,
    reason: str,
) -> Complaint:
    """Allow the reporting citizen to reopen a RESOLVED complaint (FR-05.9, FR-06.4, FR-06.5)."""
    complaint = get_citizen_complaint_for_owner(db, citizen.id, identifier)

    if complaint.status != ComplaintStatus.RESOLVED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only RESOLVED complaints can be reopened.",
        )

    complaint.status = ComplaintStatus.REOPENED
    # Clear current resolved timestamp while keeping previous resolution_notes,
    # evidence media, and RESOLUTION_SUBMITTED events intact for full history (FR-06.6).
    complaint.resolved_at = None
    # Recalculate a fresh SLA window when a complaint is reopened
    apply_sla_to_complaint(db, complaint)

    db.add(
        ComplaintEvent(
            complaint_id=complaint.id,
            actor_id=citizen.id,
            event_type=ComplaintEventType.COMPLAINT_REOPENED,
            from_status=ComplaintStatus.RESOLVED,
            to_status=ComplaintStatus.REOPENED,
            comment=reason,
            is_public=True,
        )
    )

    queued = notify_department_supervisors(
        db,
        department_id=complaint.department_id,
        kind=NotificationKind.STATUS_UPDATED,
        title=f"Complaint Reopened: {complaint.tracking_code}",
        message=(
            f"Citizen reopened complaint '{complaint.title}'. Reason: {reason}"
        ),
        complaint_id=complaint.id,
    )
    if complaint.assigned_staff is not None and complaint.assigned_staff.is_active:
        queued.append(
            queue_notification(
                db,
                recipient=complaint.assigned_staff,
                kind=NotificationKind.STATUS_UPDATED,
                title=f"Complaint Reopened: {complaint.tracking_code}",
                message=(
                    f"Citizen reopened your assigned complaint '{complaint.title}'. "
                    f"Reason: {reason}"
                ),
                complaint_id=complaint.id,
            )
        )

    db.commit()
    deliver_emails_for_notifications(db, queued)

    refreshed = db.scalar(
        select(Complaint)
        .options(
            joinedload(Complaint.category),
            joinedload(Complaint.department),
            joinedload(Complaint.sla_rule),
            selectinload(Complaint.media_items),
            selectinload(Complaint.events),
            selectinload(Complaint.escalations),
        )
        .execution_options(populate_existing=True)
        .where(Complaint.id == complaint.id)
    )
    if refreshed is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    return refreshed


def to_staff_summary_dto(complaint: Complaint) -> StaffComplaintSummaryOut:
    thumbnail = next(
        (m.file_url for m in complaint.media_items if m.media_kind == MediaKind.REPORT_EVIDENCE),
        None,
    )
    return StaffComplaintSummaryOut(
        id=complaint.id,
        tracking_code=complaint.tracking_code,
        title=complaint.title,
        status=complaint.status,
        category=CategoryBriefOut.model_validate(complaint.category),
        department=DepartmentBriefOut.model_validate(complaint.department),
        assigned_staff=(
            ActorBriefOut.model_validate(complaint.assigned_staff)
            if complaint.assigned_staff is not None
            else None
        ),
        latitude=complaint.latitude,
        longitude=complaint.longitude,
        address_landmark=complaint.address_landmark,
        thumbnail_url=thumbnail,
        sla=compute_complaint_sla_info(complaint),
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
        resolved_at=complaint.resolved_at,
    )


def to_staff_detail_dto(complaint: Complaint) -> StaffComplaintDetailOut:
    return StaffComplaintDetailOut(
        id=complaint.id,
        tracking_code=complaint.tracking_code,
        title=complaint.title,
        description=complaint.description,
        status=complaint.status,
        category=CategoryBriefOut.model_validate(complaint.category),
        department=DepartmentBriefOut.model_validate(complaint.department),
        reporter=CitizenReporterBriefOut.model_validate(complaint.citizen),
        assigned_staff=(
            ActorBriefOut.model_validate(complaint.assigned_staff)
            if complaint.assigned_staff is not None
            else None
        ),
        latitude=complaint.latitude,
        longitude=complaint.longitude,
        address_landmark=complaint.address_landmark,
        rejection_reason=complaint.rejection_reason,
        resolution_notes=complaint.resolution_notes,
        resolved_at=complaint.resolved_at,
        sla=compute_complaint_sla_info(complaint),
        escalations=[
            ComplaintEscalationOut.model_validate(e) for e in complaint.escalations
        ],
        media_items=[ComplaintMediaOut.model_validate(m) for m in complaint.media_items],
        assignments=[
            ComplaintAssignmentOut.model_validate(a) for a in complaint.assignments
        ],
        events=[ComplaintEventStaffOut.model_validate(ev) for ev in complaint.events],
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
    )
