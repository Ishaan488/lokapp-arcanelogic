"""Unauthenticated public transparency endpoints (`/api/v1/public`):
- Active municipal departments list
- Public complaint listing with keyword, category, status & PostGIS radius search (`FR-08.1`–`FR-08.4`)
- Public complaint detail with chronological progress timeline and zero PII (`FR-08.5`, `FR-08.6`, `FR-08.8`)
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.department import Department
from app.models.enums import ComplaintStatus
from app.schemas.complaint import PublicComplaintDetailOut, PublicComplaintListOut
from app.schemas.department import DepartmentBriefOut
from app.services.public_complaints import (
    get_public_complaint_detail,
    search_public_complaints,
    to_public_detail_dto,
    to_public_summary_dto,
)

router = APIRouter(prefix="/public", tags=["Public Transparency"])


@router.get(
    "/departments",
    response_model=list[DepartmentBriefOut],
    summary="List active municipal departments for public filter dropdowns",
)
def list_public_departments(
    db: Annotated[Session, Depends(get_db)],
) -> list[DepartmentBriefOut]:
    departments = db.scalars(
        select(Department)
        .where(Department.is_active.is_(True))
        .order_by(Department.name.asc())
    ).all()
    return [DepartmentBriefOut.model_validate(d) for d in departments]


@router.get(
    "/complaints",
    response_model=PublicComplaintListOut,
    summary="Browse, search & filter public complaints (zero citizen/staff PII, FR-08)",
)
def list_public_complaints(
    db: Annotated[Session, Depends(get_db)],
    q: Annotated[str | None, Query()] = None,
    category_id: Annotated[uuid.UUID | None, Query()] = None,
    category_slug: Annotated[str | None, Query()] = None,
    department_id: Annotated[uuid.UUID | None, Query()] = None,
    department_code: Annotated[str | None, Query()] = None,
    status_filter: Annotated[ComplaintStatus | None, Query(alias="status")] = None,
    location_text: Annotated[str | None, Query()] = None,
    lat: Annotated[float | None, Query()] = None,
    lon: Annotated[float | None, Query()] = None,
    radius_meters: Annotated[float, Query(ge=50.0, le=50000.0)] = 2000.0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PublicComplaintListOut:
    total, items = search_public_complaints(
        db=db,
        q=q,
        category_id=category_id,
        category_slug=category_slug,
        department_id=department_id,
        department_code=department_code,
        status_filter=status_filter,
        location_text=location_text,
        lat=lat,
        lon=lon,
        radius_meters=radius_meters,
        limit=limit,
        offset=offset,
    )
    return PublicComplaintListOut(
        total=total,
        limit=limit,
        offset=offset,
        items=[to_public_summary_dto(c) for c in items],
    )


@router.get(
    "/complaints/{identifier}",
    response_model=PublicComplaintDetailOut,
    summary="Get public complaint detail & timeline by UUID or tracking code (FR-08.5)",
)
def get_public_complaint(
    identifier: str,
    db: Annotated[Session, Depends(get_db)],
) -> PublicComplaintDetailOut:
    complaint = get_public_complaint_detail(db, identifier)
    return to_public_detail_dto(complaint)
