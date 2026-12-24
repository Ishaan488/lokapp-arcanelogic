"""User profile and staff listing schemas.

Note on privacy & security (NFR-04):
- `password_hash` is never present on any outgoing schema.
- Public complaint endpoints will NOT use `UserProfileOut`; citizen identity is
  only visible to the citizen themselves and authorized municipal personnel.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import UserRole
from app.schemas.department import DepartmentBriefOut


class UserProfileOut(BaseModel):
    """Authenticated user's own profile details."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: EmailStr
    phone: str | None = None
    role: UserRole
    department: DepartmentBriefOut | None = None
    is_active: bool
    created_at: datetime


class UserProfileUpdateRequest(BaseModel):
    """Fields a logged-in user is allowed to edit on their own profile (FR-01.4)."""

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=20)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 non-space characters.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ChangePasswordRequest(BaseModel):
    """Allows an authenticated user to change their password safely."""

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class StaffMemberOut(BaseModel):
    """Department staff member summary returned to supervisors for assignment dropdowns."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: EmailStr
    role: UserRole
    department: DepartmentBriefOut | None = None
