"""Citizen complaint reporting & tracking endpoints (`/api/v1/complaints`):
- Submit new civic issue report with optional photo & GPS pin (`FR-02.1`–`FR-02.6`, `FR-03.5`)
- List own submitted complaints (`FR-02.7`, `FR-08.7`)
- View own complaint detail by UUID or tracking code (`FR-02.7`, `FR-05.6`)
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.enums import ComplaintStatus, UserRole
from app.models.user import User
from app.schemas.complaint import (
    CitizenComplaintDetailOut,
    CitizenComplaintSummaryOut,
    ReopenComplaintRequest,
)
from app.services.complaints import (
    get_citizen_complaint_for_owner,
    list_citizen_complaints,
    submit_citizen_complaint,
    to_citizen_detail_dto,
    to_citizen_summary_dto,
)
from app.services.lifecycle import reopen_citizen_complaint
from app.services.storage import BaseStorageAdapter, get_storage_adapter

router = APIRouter(prefix="/complaints", tags=["Complaints"])


@router.post(
    "",
    response_model=CitizenComplaintDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a new civic issue report (Citizen only, FR-02)",
)
def create_complaint(
    current_user: Annotated[User, Depends(require_roles(UserRole.CITIZEN))],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[BaseStorageAdapter, Depends(get_storage_adapter)],
    title: Annotated[str, Form()],
    description: Annotated[str, Form()],
    category_id: Annotated[uuid.UUID, Form()],
    latitude: Annotated[float, Form()],
    longitude: Annotated[float, Form()],
    address_landmark: Annotated[str | None, Form()] = None,
    photo: Annotated[UploadFile | None, File()] = None,
) -> CitizenComplaintDetailOut:
    complaint = submit_citizen_complaint(
        db=db,
        citizen=current_user,
        title=title,
        description=description,
        category_id=category_id,
        latitude=latitude,
        longitude=longitude,
        address_landmark=address_landmark,
        photo=photo,
        storage=storage,
    )
    return to_citizen_detail_dto(complaint)


@router.get(
    "/mine",
    response_model=list[CitizenComplaintSummaryOut],
    summary="List complaints submitted by the logged-in citizen (FR-02.7)",
)
def list_my_complaints(
    current_user: Annotated[User, Depends(require_roles(UserRole.CITIZEN))],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[ComplaintStatus | None, Query(alias="status")] = None,
) -> list[CitizenComplaintSummaryOut]:
    complaints = list_citizen_complaints(
        db=db,
        citizen_id=current_user.id,
        status_filter=status_filter,
    )
    return [to_citizen_summary_dto(c) for c in complaints]


@router.get(
    "/mine/{identifier}",
    response_model=CitizenComplaintDetailOut,
    summary="Get a citizen's own complaint by UUID or tracking code (FR-02.7)",
)
def get_my_complaint_detail(
    identifier: str,
    current_user: Annotated[User, Depends(require_roles(UserRole.CITIZEN))],
    db: Annotated[Session, Depends(get_db)],
) -> CitizenComplaintDetailOut:
    complaint = get_citizen_complaint_for_owner(
        db=db,
        citizen_id=current_user.id,
        identifier=identifier,
    )
    return to_citizen_detail_dto(complaint)


@router.post(
    "/mine/{identifier}/reopen",
    response_model=CitizenComplaintDetailOut,
    summary="Reopen a RESOLVED complaint if the issue persists (Citizen owner only, FR-05.9, FR-06.5)",
)
def reopen_my_complaint(
    identifier: str,
    payload: ReopenComplaintRequest,
    current_user: Annotated[User, Depends(require_roles(UserRole.CITIZEN))],
    db: Annotated[Session, Depends(get_db)],
) -> CitizenComplaintDetailOut:
    complaint = reopen_citizen_complaint(
        db=db,
        citizen=current_user,
        identifier=identifier,
        reason=payload.reason,
    )
    return to_citizen_detail_dto(complaint)
