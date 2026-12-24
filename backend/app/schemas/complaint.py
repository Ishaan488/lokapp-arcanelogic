"""Complaint media, timeline event, and citizen complaint DTOs.

Note on privacy separation (FR-08.8, BR-07):
- `ComplaintMediaOut` and `ComplaintEventPublicOut` omit internal user foreign keys
  (`uploaded_by_id`, `actor_id`, `storage_key`) so timeline and photo DTOs can be
  safely shared across citizen and public responses without leaking personal data.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import ComplaintEventType, ComplaintStatus, MediaKind
from app.schemas.category import CategoryBriefOut
from app.schemas.department import DepartmentBriefOut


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
    media_items: list[ComplaintMediaOut]
    events: list[ComplaintEventPublicOut]
    created_at: datetime
    updated_at: datetime
