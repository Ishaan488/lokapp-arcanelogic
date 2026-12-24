"""Complaint media, timeline event, and citizen complaint DTOs.

Note on privacy separation (FR-08.8, BR-07):
- `ComplaintMediaOut` and `ComplaintEventPublicOut` omit internal user foreign keys
  (`uploaded_by_id`, `actor_id`, `storage_key`) so timeline and photo DTOs can be
  safely shared across citizen and public responses without leaking personal data.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import ComplaintEventType, ComplaintStatus, MediaKind, UserRole
from app.schemas.category import CategoryBriefOut
from app.schemas.department import DepartmentBriefOut
from app.schemas.sla import ComplaintEscalationOut, ComplaintSlaInfoOut


class ComplaintMediaOut(BaseModel):
    """Safe representation of a complaint or resolution photograph."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    media_kind: MediaKind
    file_url: str
    mime_type: str
    file_size_bytes: int
    created_at: datetime


class ComplaintEventPublicOut(BaseModel):
    """Chronological lifecycle entry stripped of personal user identifiers."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_type: ComplaintEventType
    from_status: ComplaintStatus | None = None
    to_status: ComplaintStatus | None = None
    comment: str | None = None
    created_at: datetime


class CitizenComplaintSummaryOut(BaseModel):
    """Compact card item returned in `GET /api/v1/complaints/mine`."""

    id: uuid.UUID
    tracking_code: str
    title: str
    status: ComplaintStatus
    category: CategoryBriefOut
    department: DepartmentBriefOut
    latitude: float
    longitude: float
    address_landmark: str | None = None
    thumbnail_url: str | None = None
    sla: ComplaintSlaInfoOut
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None


class CitizenComplaintDetailOut(BaseModel):
    """Complete view of a citizen's submitted complaint including photos & timeline."""

    id: uuid.UUID
    tracking_code: str
    title: str
    description: str
    status: ComplaintStatus
    category: CategoryBriefOut
    department: DepartmentBriefOut
    latitude: float
    longitude: float
    address_landmark: str | None = None
    rejection_reason: str | None = None
    resolution_notes: str | None = None
    resolved_at: datetime | None = None
    sla: ComplaintSlaInfoOut
    escalations: list[ComplaintEscalationOut] = Field(default_factory=list)
    media_items: list[ComplaintMediaOut]
    events: list[ComplaintEventPublicOut]
    created_at: datetime
    updated_at: datetime


# ----------------------------------------------------------------------------
# Staff / Supervisor-only nested identity & audit DTOs (never exposed publicly)
# ----------------------------------------------------------------------------


class ActorBriefOut(BaseModel):
    """Minimal user identity for internal staff queues and audit logs."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    role: UserRole


class CitizenReporterBriefOut(BaseModel):
    """Reporter contact info visible only to authorized municipal personnel."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str
    phone: str | None = None


class ComplaintAssignmentOut(BaseModel):
    """Single append-only entry from `complaint_assignments` (FR-04.4, BR-05)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    assigned_to: ActorBriefOut
    assigned_by: ActorBriefOut
    note: str | None = None
    created_at: datetime


class ComplaintEventStaffOut(BaseModel):
    """Full audit timeline entry including acting user for municipal views."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_type: ComplaintEventType
    from_status: ComplaintStatus | None = None
    to_status: ComplaintStatus | None = None
    comment: str | None = None
    is_public: bool
    actor: ActorBriefOut | None = None
    created_at: datetime


class StaffComplaintSummaryOut(BaseModel):
    """Queue item returned in department complaint queues and staff workloads."""

    id: uuid.UUID
    tracking_code: str
    title: str
    status: ComplaintStatus
    category: CategoryBriefOut
    department: DepartmentBriefOut
    assigned_staff: ActorBriefOut | None = None
    latitude: float
    longitude: float
    address_landmark: str | None = None
    thumbnail_url: str | None = None
    sla: ComplaintSlaInfoOut
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None


class StaffComplaintDetailOut(BaseModel):
    """Complete operational record visible to authorized municipal personnel."""

    id: uuid.UUID
    tracking_code: str
    title: str
    description: str
    status: ComplaintStatus
    category: CategoryBriefOut
    department: DepartmentBriefOut
    reporter: CitizenReporterBriefOut
    assigned_staff: ActorBriefOut | None = None
    latitude: float
    longitude: float
    address_landmark: str | None = None
    rejection_reason: str | None = None
    resolution_notes: str | None = None
    resolved_at: datetime | None = None
    sla: ComplaintSlaInfoOut
    escalations: list[ComplaintEscalationOut] = Field(default_factory=list)
    media_items: list[ComplaintMediaOut]
    assignments: list[ComplaintAssignmentOut]
    events: list[ComplaintEventStaffOut]
    created_at: datetime
    updated_at: datetime


# ----------------------------------------------------------------------------
# Lifecycle Action Request Payloads
# ----------------------------------------------------------------------------


class AssignComplaintRequest(BaseModel):
    """Supervisor/Admin payload to assign or reassign a complaint (FR-04.2, FR-04.3)."""

    staff_id: uuid.UUID
    note: str | None = Field(default=None, max_length=1000)

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class StatusTransitionRequest(BaseModel):
    """Authorized transition to `UNDER_REVIEW` or `IN_PROGRESS` (FR-05.3)."""

    to_status: ComplaintStatus
    comment: str | None = Field(default=None, max_length=2000)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class RejectComplaintRequest(BaseModel):
    """Mandatory explanation when rejecting a complaint (FR-05.8, BR-09)."""

    reason: str = Field(min_length=10, max_length=2000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError(
                "Rejection explanation must be at least 10 non-space characters."
            )
        return cleaned


class ReopenComplaintRequest(BaseModel):
    """Citizen explanation when reopening a resolved complaint (FR-05.9, FR-06.5)."""

    reason: str = Field(min_length=10, max_length=2000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError(
                "Reopen explanation must be at least 10 non-space characters."
            )
        return cleaned


# ----------------------------------------------------------------------------
# Public Transparency DTOs (STRICTLY PII-FREE — FR-08.8, BR-07, NFR-04)
# ----------------------------------------------------------------------------


class PublicComplaintSummaryOut(BaseModel):
    """Sanitized complaint summary safe for unauthenticated public browsing."""

    id: uuid.UUID
    tracking_code: str
    title: str
    status: ComplaintStatus
    category: CategoryBriefOut
    department: DepartmentBriefOut
    latitude: float
    longitude: float
    address_landmark: str | None = None
    thumbnail_url: str | None = None
    elapsed_hours: float
    sla: ComplaintSlaInfoOut
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None


class PublicComplaintListOut(BaseModel):
    """Paginated response wrapper for public complaint search & listing."""

    total: int
    limit: int
    offset: int
    items: list[PublicComplaintSummaryOut]


class PublicComplaintDetailOut(BaseModel):
    """Sanitized complaint detail & timeline with zero citizen/staff PII."""

    id: uuid.UUID
    tracking_code: str
    title: str
    description: str
    status: ComplaintStatus
    category: CategoryBriefOut
    department: DepartmentBriefOut
    latitude: float
    longitude: float
    address_landmark: str | None = None
    rejection_reason: str | None = None
    resolution_notes: str | None = None
    resolved_at: datetime | None = None
    elapsed_hours: float
    sla: ComplaintSlaInfoOut
    media_items: list[ComplaintMediaOut]
    events: list[ComplaintEventPublicOut]
    created_at: datetime
    updated_at: datetime
