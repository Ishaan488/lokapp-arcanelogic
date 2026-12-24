"""Staff & Supervisor operational endpoints (`/api/v1/staff/complaints`):
- Department queue & staff workload listing (`FR-04.1`, `FR-04.5`, `FR-04.6`)
- Assign / reassign complaint to department staff (`FR-04.2`–`FR-04.4`, `BR-05`)
- Status transitions (`UNDER_REVIEW`, `IN_PROGRESS`) (`FR-05.1`–`FR-05.4`)
- Reject complaint with mandatory reason (`FR-05.8`, `BR-09`)
- Resolve complaint with notes & optional evidence photo (`FR-06.1`–`FR-06.3`, `FR-06.6`)
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.enums import ComplaintStatus, UserRole
from app.models.user import User
from app.schemas.complaint import (
    AssignComplaintRequest,
    RejectComplaintRequest,
    StaffComplaintDetailOut,
    StaffComplaintSummaryOut,
    StatusTransitionRequest,
)
from app.services.lifecycle import (
    assign_complaint_to_staff,
    get_complaint_for_municipal_user,
    list_municipal_complaints,
    reject_complaint,
    resolve_complaint,
    to_staff_detail_dto,
    to_staff_summary_dto,
    transition_complaint_status,
)
from app.services.storage import BaseStorageAdapter, get_storage_adapter

router = APIRouter(prefix="/staff/complaints", tags=["Staff & Supervisor Operations"])

MUNICIPAL_ROLES = (
    UserRole.MUNICIPAL_STAFF,
    UserRole.DEPARTMENT_SUPERVISOR,
    UserRole.MUNICIPAL_ADMIN,
)
SUPERVISOR_ROLES = (
    UserRole.DEPARTMENT_SUPERVISOR,
    UserRole.MUNICIPAL_ADMIN,
)


@router.get(
    "",
    response_model=list[StaffComplaintSummaryOut],
    summary="List department complaint queue (strictly scoped to caller's department, FR-04.1)",
)
def list_department_queue(
    current_user: Annotated[User, Depends(require_roles(*MUNICIPAL_ROLES))],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[ComplaintStatus | None, Query(alias="status")] = None,
    category_id: Annotated[uuid.UUID | None, Query()] = None,
    department_id: Annotated[uuid.UUID | None, Query()] = None,
    assigned_to_me: Annotated[bool, Query()] = False,
    unassigned_only: Annotated[bool, Query()] = False,
    assigned_staff_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[StaffComplaintSummaryOut]:
    complaints = list_municipal_complaints(
        db=db,
        actor=current_user,
        department_id=department_id,
        status_filter=status_filter,
        category_id=category_id,
        assigned_to_me=assigned_to_me,
        unassigned_only=unassigned_only,
        assigned_staff_id=assigned_staff_id,
    )
    return [to_staff_summary_dto(c) for c in complaints]


# Declared BEFORE `/{identifier}` so FastAPI matches `/workload` literally.
@router.get(
    "/workload",
    response_model=list[StaffComplaintSummaryOut],
    summary="List complaints assigned to the logged-in staff member (FR-04.5)",
)
def list_my_assigned_workload(
    current_user: Annotated[User, Depends(require_roles(UserRole.MUNICIPAL_STAFF))],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[ComplaintStatus | None, Query(alias="status")] = None,
) -> list[StaffComplaintSummaryOut]:
    complaints = list_municipal_complaints(
        db=db,
        actor=current_user,
        status_filter=status_filter,
        assigned_to_me=True,
    )
    return [to_staff_summary_dto(c) for c in complaints]


@router.get(
    "/{identifier}",
    response_model=StaffComplaintDetailOut,
    summary="Get full operational complaint details including assignment & audit history",
)
def get_staff_complaint_detail(
    identifier: str,
    current_user: Annotated[User, Depends(require_roles(*MUNICIPAL_ROLES))],
    db: Annotated[Session, Depends(get_db)],
) -> StaffComplaintDetailOut:
    complaint = get_complaint_for_municipal_user(db, identifier, current_user)
    return to_staff_detail_dto(complaint)


@router.post(
    "/{identifier}/assign",
    response_model=StaffComplaintDetailOut,
    summary="Assign or reassign a complaint to department staff (Supervisor/Admin, FR-04.2–FR-04.4)",
)
def assign_staff(
    identifier: str,
    payload: AssignComplaintRequest,
    current_user: Annotated[User, Depends(require_roles(*SUPERVISOR_ROLES))],
    db: Annotated[Session, Depends(get_db)],
) -> StaffComplaintDetailOut:
    complaint = assign_complaint_to_staff(
        db=db,
        identifier=identifier,
        actor=current_user,
        staff_id=payload.staff_id,
        note=payload.note,
    )
    return to_staff_detail_dto(complaint)


@router.post(
    "/{identifier}/status",
    response_model=StaffComplaintDetailOut,
    summary="Transition complaint to UNDER_REVIEW or IN_PROGRESS (FR-05.3)",
)
def update_status(
    identifier: str,
    payload: StatusTransitionRequest,
    current_user: Annotated[User, Depends(require_roles(*MUNICIPAL_ROLES))],
    db: Annotated[Session, Depends(get_db)],
) -> StaffComplaintDetailOut:
    complaint = transition_complaint_status(
        db=db,
        identifier=identifier,
        actor=current_user,
        to_status=payload.to_status,
        comment=payload.comment,
    )
    return to_staff_detail_dto(complaint)


@router.post(
    "/{identifier}/reject",
    response_model=StaffComplaintDetailOut,
    summary="Reject a complaint with a mandatory explanation (Supervisor/Admin, FR-05.8)",
)
def reject_existing_complaint(
    identifier: str,
    payload: RejectComplaintRequest,
    current_user: Annotated[User, Depends(require_roles(*SUPERVISOR_ROLES))],
    db: Annotated[Session, Depends(get_db)],
) -> StaffComplaintDetailOut:
    complaint = reject_complaint(
        db=db,
        identifier=identifier,
        actor=current_user,
        reason=payload.reason,
    )
    return to_staff_detail_dto(complaint)


@router.post(
    "/{identifier}/resolve",
    response_model=StaffComplaintDetailOut,
    summary="Resolve an IN_PROGRESS complaint with notes & optional photo proof (FR-06)",
)
def resolve_existing_complaint(
    identifier: str,
    current_user: Annotated[User, Depends(require_roles(*MUNICIPAL_ROLES))],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[BaseStorageAdapter, Depends(get_storage_adapter)],
    resolution_notes: Annotated[str, Form()],
    evidence_photo: Annotated[UploadFile | None, File()] = None,
) -> StaffComplaintDetailOut:
    complaint = resolve_complaint(
        db=db,
        identifier=identifier,
        actor=current_user,
        resolution_notes=resolution_notes,
        evidence_photo=evidence_photo,
        storage=storage,
    )
    return to_staff_detail_dto(complaint)
