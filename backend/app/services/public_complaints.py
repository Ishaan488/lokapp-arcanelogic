"""Public transparency search, filter & PII-stripping service (`FR-08`, `BR-07`, `NFR-04`).

In plain words:
- Anyone can browse, search, and filter civic complaints and follow their progress timeline.
- Exact home/doorstep coordinates are rounded to 3 decimal places (~110m block accuracy)
  in public responses while PostGIS still computes radius filters accurately in meters
  inside the database.
- All citizen and staff personal details (names, emails, phones, user IDs) are completely
  excluded from outgoing DTOs.
"""

import math
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from geoalchemy2.types import Geography
from sqlalchemy import cast, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.category import Category
from app.models.complaint import Complaint
from app.models.department import Department
from app.models.enums import ComplaintStatus, MediaKind
from app.schemas.category import CategoryBriefOut
from app.schemas.complaint import (
    ComplaintEventPublicOut,
    ComplaintMediaOut,
    PublicComplaintDetailOut,
    PublicComplaintSummaryOut,
)
from app.schemas.department import DepartmentBriefOut
from app.services.sla import compute_complaint_sla_info

# ~110m neighborhood precision so public map pins never expose exact private residences (FR-08.2)
PUBLIC_COORDINATE_DECIMALS = 3


def compute_elapsed_hours(complaint: Complaint) -> float:
    """Calculate elapsed hours (or resolution duration if closed) for transparency (FR-08.6)."""
    if complaint.status == ComplaintStatus.RESOLVED and complaint.resolved_at is not None:
        end_time = complaint.resolved_at
    elif complaint.status == ComplaintStatus.REJECTED:
        end_time = complaint.updated_at
    else:
        end_time = datetime.now(UTC)

    created = complaint.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    if end_time.tzinfo is None:
        end_time = end_time.replace(tzinfo=UTC)

    seconds = max(0.0, (end_time - created).total_seconds())
    return round(seconds / 3600.0, 1)


def _escape_like(term: str) -> str:
    """Escape SQL LIKE wildcards so user queries match literal characters safely."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_public_complaints(
    *,
    db: Session,
    q: str | None = None,
    category_id: uuid.UUID | None = None,
    category_slug: str | None = None,
    department_id: uuid.UUID | None = None,
    department_code: str | None = None,
    status_filter: ComplaintStatus | None = None,
    location_text: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    radius_meters: float = 2000.0,
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[Complaint]]:
    """Search and filter publicly visible complaints using keyword + PostGIS radius queries."""
    filters = []

    if q is not None and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        filters.append(
            or_(
                Complaint.tracking_code.ilike(pattern, escape="\\"),
                Complaint.title.ilike(pattern, escape="\\"),
                Complaint.description.ilike(pattern, escape="\\"),
                Complaint.address_landmark.ilike(pattern, escape="\\"),
            )
        )

    if category_id is not None:
        filters.append(Complaint.category_id == category_id)
    if category_slug is not None and category_slug.strip():
        filters.append(
            Complaint.category.has(Category.slug == category_slug.strip().lower())
        )

    if department_id is not None:
        filters.append(Complaint.department_id == department_id)
    if department_code is not None and department_code.strip():
        filters.append(
            Complaint.department.has(Department.code == department_code.strip().upper())
        )

    if status_filter is not None:
        filters.append(Complaint.status == status_filter)

    if location_text is not None and location_text.strip():
        loc_pattern = f"%{_escape_like(location_text.strip())}%"
        filters.append(Complaint.address_landmark.ilike(loc_pattern, escape="\\"))

    if (lat is None) != (lon is None):
        raise HTTPException(
            status_code=422,
            detail="Both 'lat' and 'lon' must be provided together for location radius filtering.",
        )

    if lat is not None and lon is not None:
        if not math.isfinite(lat) or lat < -90.0 or lat > 90.0:
            raise HTTPException(
                status_code=422,
                detail="Latitude must be a valid number between -90 and 90.",
            )
        if not math.isfinite(lon) or lon < -180.0 or lon > 180.0:
            raise HTTPException(
                status_code=422,
                detail="Longitude must be a valid number between -180 and 180.",
            )
        if not math.isfinite(radius_meters) or radius_meters < 50.0 or radius_meters > 50000.0:
            raise HTTPException(
                status_code=422,
                detail="radius_meters must be between 50 and 50000 meters.",
            )

        # PostGIS ST_MakePoint uses (longitude, latitude) axis order
        search_point = cast(func.ST_SetSRID(func.ST_MakePoint(lon, lat), 4326), Geography)
        filters.append(func.ST_DWithin(Complaint.location, search_point, radius_meters))

    total = db.scalar(select(func.count()).select_from(Complaint).where(*filters)) or 0

    items_stmt = (
        select(Complaint)
        .options(
            joinedload(Complaint.category),
            joinedload(Complaint.department),
            joinedload(Complaint.sla_rule),
            selectinload(Complaint.media_items),
        )
        .where(*filters)
        .order_by(Complaint.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    items = list(db.scalars(items_stmt).all())
    return int(total), items


def get_public_complaint_detail(db: Session, identifier: str) -> Complaint:
    """Load a single complaint by UUID or tracking code for public viewing."""
    cleaned = identifier.strip()
    stmt = (
        select(Complaint)
        .options(
            joinedload(Complaint.category),
            joinedload(Complaint.department),
            joinedload(Complaint.sla_rule),
            selectinload(Complaint.media_items),
            selectinload(Complaint.events),
        )
        .execution_options(populate_existing=True)
    )
    try:
        complaint_uuid = uuid.UUID(cleaned)
        stmt = stmt.where(Complaint.id == complaint_uuid)
    except ValueError:
        stmt = stmt.where(Complaint.tracking_code == cleaned.upper())

    complaint = db.scalar(stmt)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    return complaint


def to_public_summary_dto(complaint: Complaint) -> PublicComplaintSummaryOut:
    thumbnail = next(
        (m.file_url for m in complaint.media_items if m.media_kind == MediaKind.REPORT_EVIDENCE),
        None,
    )
    return PublicComplaintSummaryOut(
        id=complaint.id,
        tracking_code=complaint.tracking_code,
        title=complaint.title,
        status=complaint.status,
        category=CategoryBriefOut.model_validate(complaint.category),
        department=DepartmentBriefOut.model_validate(complaint.department),
        latitude=round(complaint.latitude, PUBLIC_COORDINATE_DECIMALS),
        longitude=round(complaint.longitude, PUBLIC_COORDINATE_DECIMALS),
        address_landmark=complaint.address_landmark,
        thumbnail_url=thumbnail,
        elapsed_hours=compute_elapsed_hours(complaint),
        sla=compute_complaint_sla_info(complaint),
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
        resolved_at=complaint.resolved_at,
    )


def to_public_detail_dto(complaint: Complaint) -> PublicComplaintDetailOut:
    public_events = [
        ComplaintEventPublicOut.model_validate(ev)
        for ev in complaint.events
        if ev.is_public
    ]
    return PublicComplaintDetailOut(
        id=complaint.id,
        tracking_code=complaint.tracking_code,
        title=complaint.title,
        description=complaint.description,
        status=complaint.status,
        category=CategoryBriefOut.model_validate(complaint.category),
        department=DepartmentBriefOut.model_validate(complaint.department),
        latitude=round(complaint.latitude, PUBLIC_COORDINATE_DECIMALS),
        longitude=round(complaint.longitude, PUBLIC_COORDINATE_DECIMALS),
        address_landmark=complaint.address_landmark,
        rejection_reason=complaint.rejection_reason,
        resolution_notes=complaint.resolution_notes,
        resolved_at=complaint.resolved_at,
        elapsed_hours=compute_elapsed_hours(complaint),
        sla=compute_complaint_sla_info(complaint),
        media_items=[ComplaintMediaOut.model_validate(m) for m in complaint.media_items],
        events=public_events,
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
    )
