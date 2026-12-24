"""Pydantic v2 schemas for Municipal Administration APIs (v0.2 — FR-12)."""

import re
import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import UserRole
from app.schemas.category import CategoryBriefOut
from app.schemas.complaint import ActorBriefOut
from app.schemas.department import DepartmentBriefOut

DEPT_CODE_RE = re.compile(r"^[A-Z0-9_]{2,50}$")
CAT_SLUG_RE = re.compile(r"^[a-z0-9_-]{2,50}$")


# ----------------------------------------------------------------------------
# Departments (FR-12.1)
# ----------------------------------------------------------------------------


class AdminDepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AdminDepartmentCreate(BaseModel):
    code: str = Field(min_length=2, max_length=50)
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not DEPT_CODE_RE.match(cleaned):
            raise ValueError(
                "Department code must be 2–50 characters using A-Z, 0-9, or underscores."
            )
        return cleaned

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Department name must contain at least 2 non-space characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AdminDepartmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Department name must contain at least 2 non-space characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


# ----------------------------------------------------------------------------
# Categories & Department Mappings (FR-12.4, FR-12.5)
# ----------------------------------------------------------------------------


class AdminCategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    description: str | None = None
    default_department: DepartmentBriefOut
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AdminCategoryCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=50)
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    default_department_id: uuid.UUID

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not CAT_SLUG_RE.match(cleaned):
            raise ValueError(
                "Category slug must be 2–50 characters using a-z, 0-9, hyphens, or underscores."
            )
        return cleaned

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Category name must contain at least 2 non-space characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AdminCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    default_department_id: uuid.UUID | None = None
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Category name must contain at least 2 non-space characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


# ----------------------------------------------------------------------------
# Users, Municipal Staff & Roles (FR-12.2, FR-12.3)
# ----------------------------------------------------------------------------


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: EmailStr
    phone: str | None = None
    role: UserRole
    department: DepartmentBriefOut | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AdminUserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole
    department_id: uuid.UUID | None = None

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 non-space characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AdminUserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=20)
    role: UserRole | None = None
    department_id: uuid.UUID | None = None
    is_active: bool | None = None
    new_password: str | None = Field(default=None, min_length=8, max_length=128)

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


# ----------------------------------------------------------------------------
# SLA & Escalation Rules (FR-12.6)
# ----------------------------------------------------------------------------


class AdminSlaRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    category_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    category: CategoryBriefOut | None = None
    department: DepartmentBriefOut | None = None
    response_target_hours: int
    resolution_target_hours: int
    approaching_threshold_pct: int
    escalate_to_supervisor: bool
    escalate_to_official_after_hours: int | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AdminSlaRuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    category_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    response_target_hours: int = Field(ge=1, le=720)
    resolution_target_hours: int = Field(ge=1, le=2160)
    approaching_threshold_pct: int = Field(default=75, ge=10, le=95)
    escalate_to_supervisor: bool = True
    escalate_to_official_after_hours: int | None = Field(default=24, ge=1, le=2160)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("SLA rule name must contain at least 2 non-space characters.")
        return cleaned


class AdminSlaRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    response_target_hours: int | None = Field(default=None, ge=1, le=720)
    resolution_target_hours: int | None = Field(default=None, ge=1, le=2160)
    approaching_threshold_pct: int | None = Field(default=None, ge=10, le=95)
    escalate_to_supervisor: bool | None = None
    escalate_to_official_after_hours: int | None = Field(default=None, ge=1, le=2160)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("SLA rule name must contain at least 2 non-space characters.")
        return cleaned


# ----------------------------------------------------------------------------
# Admin Audit Log Viewer (FR-12.7)
# ----------------------------------------------------------------------------


class AdminAuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    target_type: str
    target_id: str
    summary: str
    metadata_json: dict[str, Any] | None = None
    actor: ActorBriefOut | None = None
    created_at: datetime
