"""Complaint submission, deterministic routing, and citizen retrieval service.

Covers:
- `FR-02.1` to `FR-02.8`: Validated report creation with GPS point, optional photo,
  and collision-free `LOK-YYYY-NNNNN` tracking ID (`BR-01`, `BR-02`).
- `FR-03.5`: Deterministic routing to the category's mapped municipal department.
- `FR-05.4`, `FR-05.5`, `BR-04`: Initial `COMPLAINT_SUBMITTED` and `DEPARTMENT_ROUTED`
  audit timeline entries written in the same database transaction.
"""

import math
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, UploadFile, status
from geoalchemy2.elements import WKTElement
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.category import Category
from app.models.complaint import (
    Complaint,
    ComplaintEvent,
    ComplaintMedia,
    complaint_tracking_seq,
)
from app.models.enums import (
    ComplaintEventType,
    ComplaintStatus,
    MediaKind,
    NotificationKind,
)
from app.models.user import User
from app.schemas.category import CategoryBriefOut
from app.schemas.complaint import (
    CitizenComplaintDetailOut,
    CitizenComplaintSummaryOut,
    ComplaintEventPublicOut,
    ComplaintMediaOut,
)
from app.schemas.department import DepartmentBriefOut
from app.schemas.sla import ComplaintEscalationOut
from app.services.notifications import deliver_emails_for_notifications, queue_notification
from app.services.sla import apply_sla_to_complaint, compute_complaint_sla_info
from app.services.storage import BaseStorageAdapter, StoredMediaFile


def validate_complaint_inputs(
    *,
    title: str,
    description: str,
    latitude: float,
    longitude: float,
    address_landmark: str | None,
) -> tuple[str, str, str | None]:
    """Validate and sanitize complaint text fields and geographic coordinates (FR-02.4, BR-02)."""
    clean_title = title.strip()
    if len(clean_title) < 5 or len(clean_title) > 200:
        raise HTTPException(
            status_code=422,
            detail="Complaint title must be between 5 and 200 non-space characters.",
        )

    clean_desc = description.strip()
    if len(clean_desc) < 10 or len(clean_desc) > 5000:
        raise HTTPException(
            status_code=422,
            detail="Complaint description must be between 10 and 5000 non-space characters.",
        )

    if not math.isfinite(latitude) or latitude < -90.0 or latitude > 90.0:
        raise HTTPException(
            status_code=422,
            detail="Latitude must be a valid number between -90 and 90.",
        )
    if not math.isfinite(longitude) or longitude < -180.0 or longitude > 180.0:
        raise HTTPException(
            status_code=422,
            detail="Longitude must be a valid number between -180 and 180.",
        )

    clean_landmark: str | None = None
    if address_landmark is not None:
        stripped = address_landmark.strip()
        if len(stripped) > 300:
            raise HTTPException(
                status_code=422,
                detail="Address or landmark cannot exceed 300 characters.",
            )
        clean_landmark = stripped or None

    return clean_title, clean_desc, clean_landmark


def generate_tracking_code(db: Session) -> str:
    """Generate a collision-free human-readable ID like `LOK-2026-00001` (FR-02.5, BR-01)."""
    seq_number = db.scalar(select(complaint_tracking_seq.next_value()))
    current_year = datetime.now(UTC).year
    return f"LOK-{current_year}-{int(seq_number):05d}"


def submit_citizen_complaint(
    *,
    db: Session,
    citizen: User,
    title: str,
    description: str,
    category_id: uuid.UUID,
    latitude: float,
    longitude: float,
    address_landmark: str | None,
    photo: UploadFile | None,
    storage: BaseStorageAdapter,
) -> Complaint:
    """Validate, store optional photo, create PostGIS complaint, route to department, and log events."""
    clean_title, clean_desc, clean_landmark = validate_complaint_inputs(
        title=title,
        description=description,
        latitude=latitude,
        longitude=longitude,
        address_landmark=address_landmark,
    )

    category = db.scalar(
        select(Category)
        .options(joinedload(Category.default_department))
        .where(Category.id == category_id, Category.is_active.is_(True))
    )
    if category is None or not category.default_department.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected issue category is invalid or currently inactive.",
        )

    stored_photo: StoredMediaFile | None = None
    if photo is not None and photo.filename:
        stored_photo = storage.save_image(photo, subfolder="reports")

    try:
        tracking_code = generate_tracking_code(db)
        # PostGIS WKT uses X Y order => POINT(longitude latitude)
        point_wkt = WKTElement(f"POINT({longitude} {latitude})", srid=4326)

        complaint = Complaint(
            tracking_code=tracking_code,
            citizen_id=citizen.id,
            title=clean_title,
            description=clean_desc,
            category_id=category.id,
            department_id=category.default_department_id,
            status=ComplaintStatus.SUBMITTED,
            location=point_wkt,
            latitude=latitude,
            longitude=longitude,
            address_landmark=clean_landmark,
        )
        apply_sla_to_complaint(db, complaint)
        db.add(complaint)
        db.flush()

        if stored_photo is not None:
            db.add(
                ComplaintMedia(
                    complaint_id=complaint.id,
                    uploaded_by_id=citizen.id,
                    media_kind=MediaKind.REPORT_EVIDENCE,
                    storage_provider=stored_photo.storage_provider,
                    storage_key=stored_photo.storage_key,
                    file_url=stored_photo.file_url,
                    mime_type=stored_photo.mime_type,
                    file_size_bytes=stored_photo.file_size_bytes,
                )
            )

        # Immutable audit & progress timeline entries (FR-05.4, FR-05.5, BR-04)
        db.add(
            ComplaintEvent(
                complaint_id=complaint.id,
                actor_id=citizen.id,
                event_type=ComplaintEventType.COMPLAINT_SUBMITTED,
                from_status=None,
                to_status=ComplaintStatus.SUBMITTED,
                comment="Complaint submitted by citizen.",
                is_public=True,
            )
        )
        db.add(
            ComplaintEvent(
                complaint_id=complaint.id,
                actor_id=None,
                event_type=ComplaintEventType.DEPARTMENT_ROUTED,
                from_status=ComplaintStatus.SUBMITTED,
                to_status=ComplaintStatus.SUBMITTED,
                comment=(
                    f"Routed to {category.default_department.name} "
                    f"for category '{category.name}'."
                ),
                is_public=True,
            )
        )

        # Queue citizen confirmation notification (FR-09.1)
        due_text = (
            f" Target resolution by {complaint.resolution_due_at.strftime('%Y-%m-%d %H:%M UTC')}."
            if complaint.resolution_due_at is not None
            else ""
        )
        queued = [
            queue_notification(
                db,
                recipient=citizen,
                kind=NotificationKind.COMPLAINT_SUBMITTED,
                title=f"Complaint Received: {tracking_code}",
                message=(
                    f"Your report '{clean_title}' has been submitted and routed to "
                    f"{category.default_department.name}.{due_text}"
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
    return load_complaint_with_relations(db, complaint.id)


def load_complaint_with_relations(db: Session, complaint_id: uuid.UUID) -> Complaint:
    """Eager-load category, department, SLA, media, escalations, and events for serialization."""
    complaint = db.scalar(
        select(Complaint)
        .options(
            joinedload(Complaint.category),
            joinedload(Complaint.department),
            joinedload(Complaint.sla_rule),
            selectinload(Complaint.media_items),
            selectinload(Complaint.events),
            selectinload(Complaint.escalations),
        )
        .where(Complaint.id == complaint_id)
    )
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    return complaint


def list_citizen_complaints(
    db: Session,
    citizen_id: uuid.UUID,
    status_filter: ComplaintStatus | None = None,
) -> list[Complaint]:
    """List complaints submitted by the given citizen, newest first (FR-02.7)."""
    stmt = (
        select(Complaint)
        .options(
            joinedload(Complaint.category),
            joinedload(Complaint.department),
            joinedload(Complaint.sla_rule),
            selectinload(Complaint.media_items),
        )
        .where(Complaint.citizen_id == citizen_id)
    )
    if status_filter is not None:
        stmt = stmt.where(Complaint.status == status_filter)
    stmt = stmt.order_by(Complaint.created_at.desc())
    return list(db.scalars(stmt).all())


def get_citizen_complaint_for_owner(
    db: Session,
    citizen_id: uuid.UUID,
    identifier: str,
) -> Complaint:
    """Fetch a single complaint by UUID or tracking code, strictly scoped to its owner."""
    stmt = select(Complaint).options(
        joinedload(Complaint.category),
        joinedload(Complaint.department),
        joinedload(Complaint.sla_rule),
        joinedload(Complaint.assigned_staff),
        selectinload(Complaint.media_items),
        selectinload(Complaint.events),
        selectinload(Complaint.escalations),
    )
    try:
        complaint_uuid = uuid.UUID(identifier.strip())
        stmt = stmt.where(
            Complaint.id == complaint_uuid,
            Complaint.citizen_id == citizen_id,
        )
    except ValueError:
        stmt = stmt.where(
            Complaint.tracking_code == identifier.strip().upper(),
            Complaint.citizen_id == citizen_id,
        )

    complaint = db.scalar(stmt)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    return complaint


def to_citizen_summary_dto(complaint: Complaint) -> CitizenComplaintSummaryOut:
    thumbnail = next(
        (m.file_url for m in complaint.media_items if m.media_kind == MediaKind.REPORT_EVIDENCE),
        None,
    )
    return CitizenComplaintSummaryOut(
        id=complaint.id,
        tracking_code=complaint.tracking_code,
        title=complaint.title,
        status=complaint.status,
        category=CategoryBriefOut.model_validate(complaint.category),
        department=DepartmentBriefOut.model_validate(complaint.department),
        latitude=complaint.latitude,
        longitude=complaint.longitude,
        address_landmark=complaint.address_landmark,
        thumbnail_url=thumbnail,
        sla=compute_complaint_sla_info(complaint),
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
        resolved_at=complaint.resolved_at,
    )


def to_citizen_detail_dto(complaint: Complaint) -> CitizenComplaintDetailOut:
    visible_events = [
        ComplaintEventPublicOut.model_validate(ev)
        for ev in complaint.events
        if ev.is_public
    ]
    return CitizenComplaintDetailOut(
        id=complaint.id,
        tracking_code=complaint.tracking_code,
        title=complaint.title,
        description=complaint.description,
        status=complaint.status,
        category=CategoryBriefOut.model_validate(complaint.category),
        department=DepartmentBriefOut.model_validate(complaint.department),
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
        events=visible_events,
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
    )
