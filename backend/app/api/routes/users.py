"""User profile & department staff listing endpoints (`/api/v1/users`):
- View & edit own basic profile (`FR-01.4`)
- Change own password (`FR-01.3`, `FR-01.4`)
- List department staff for complaint assignment, strictly guarded by RBAC (`FR-01.5`, `FR-01.6`)
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.security import hash_password, verify_password
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.user import (
    ChangePasswordRequest,
    StaffMemberOut,
    UserProfileOut,
    UserProfileUpdateRequest,
)

router = APIRouter(prefix="/users", tags=["Users & Profiles"])


@router.get(
    "/me",
    response_model=UserProfileOut,
    summary="Get the currently authenticated user's profile (FR-01.4)",
)
def get_my_profile(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserProfileOut:
    return UserProfileOut.model_validate(current_user)


@router.patch(
    "/me",
    response_model=UserProfileOut,
    summary="Update basic profile details (full name, phone) (FR-01.4)",
)
def update_my_profile(
    payload: UserProfileUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserProfileOut:
    update_data = payload.model_dump(exclude_unset=True)
    if "full_name" in update_data and update_data["full_name"] is not None:
        current_user.full_name = update_data["full_name"]
    if "phone" in update_data:
        current_user.phone = update_data["phone"]

    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return UserProfileOut.model_validate(current_user)


@router.post(
    "/me/password",
    response_model=MessageResponse,
    summary="Change the currently authenticated user's password",
)
def change_my_password(
    payload: ChangePasswordRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from your current password.",
        )

    current_user.password_hash = hash_password(payload.new_password)
    db.add(current_user)
    db.commit()
    return MessageResponse(message="Password updated successfully.")


@router.get(
    "/department-staff",
    response_model=list[StaffMemberOut],
    summary="List active municipal staff for assignment (Supervisor & Admin only, FR-01.6)",
)
def list_department_staff(
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.DEPARTMENT_SUPERVISOR, UserRole.MUNICIPAL_ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    department_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[StaffMemberOut]:
    stmt = (
        select(User)
        .options(joinedload(User.department))
        .where(
            User.role == UserRole.MUNICIPAL_STAFF,
            User.is_active.is_(True),
        )
        .order_by(User.full_name.asc())
    )

    if current_user.role == UserRole.DEPARTMENT_SUPERVISOR:
        if current_user.department_id is None:
            return []
        # Supervisors may only view staff belonging to their own department
        stmt = stmt.where(User.department_id == current_user.department_id)
    elif department_id is not None:
        stmt = stmt.where(User.department_id == department_id)

    staff_members = db.scalars(stmt).all()
    return [StaffMemberOut.model_validate(member) for member in staff_members]
