"""Core complaint tables:
- `complaints`: Current state & PostGIS location of every civic issue report.
- `complaint_media`: Citizen issue photos & staff resolution proof photos.
- `complaint_assignments`: Append-only record of every staff assignment/reassignment.
- `complaint_events`: Append-only chronological audit & lifecycle history.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from geoalchemy2 import Geography
from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    Sequence,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin
from app.models.enums import ComplaintEventType, ComplaintStatus, MediaKind

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.department import Department
    from app.models.sla import ComplaintEscalation, SlaRule
    from app.models.user import User


# PostgreSQL sequence used to generate collision-free human-readable IDs
# such as `LOK-2026-00001` (FR-02.5, BR-01).
complaint_tracking_seq = Sequence("complaint_tracking_seq", start=1, increment=1)


class Complaint(Base, TimestampMixin):
    """A civic issue reported by a citizen and managed through the 7-stage lifecycle."""

    __tablename__ = "complaints"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    tracking_code: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        index=True,
        nullable=False,
    )
    citizen_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("categories.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    assigned_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    status: Mapped[ComplaintStatus] = mapped_column(
        Enum(ComplaintStatus, name="complaint_status_enum"),
        default=ComplaintStatus.SUBMITTED,
        index=True,
        nullable=False,
    )

    # PostGIS spatial point (WGS84 longitude/latitude) for meter-accurate radius & hotspot queries
    location: Mapped[Any] = mapped_column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=True),
        nullable=False,
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    address_landmark: Mapped[str | None] = mapped_column(String(300), nullable=True)

    # Populated when status moves to REJECTED (BR-09) or RESOLVED (FR-06)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # SLA tracking & escalation state (v0.2 — FR-07)
    sla_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sla_rules.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    response_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolution_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=True,
    )
    first_responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    sla_approaching_notified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    sla_breached_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    escalation_level: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )

    citizen: Mapped["User"] = relationship(
        "User",
        foreign_keys=[citizen_id],
        back_populates="reported_complaints",
    )
    assigned_staff: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[assigned_staff_id],
        back_populates="assigned_complaints",
    )
    category: Mapped["Category"] = relationship("Category", back_populates="complaints")
    department: Mapped["Department"] = relationship("Department", back_populates="complaints")
    sla_rule: Mapped["SlaRule | None"] = relationship("SlaRule")

    media_items: Mapped[list["ComplaintMedia"]] = relationship(
        "ComplaintMedia",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintMedia.created_at.asc()",
    )
    assignments: Mapped[list["ComplaintAssignment"]] = relationship(
        "ComplaintAssignment",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintAssignment.created_at.asc()",
    )
    events: Mapped[list["ComplaintEvent"]] = relationship(
        "ComplaintEvent",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintEvent.created_at.asc()",
    )
    escalations: Mapped[list["ComplaintEscalation"]] = relationship(
        "ComplaintEscalation",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintEscalation.created_at.asc()",
    )


class ComplaintMedia(Base):
    """Stores photos attached either during issue reporting or during repair resolution."""

    __tablename__ = "complaint_media"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    complaint_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("complaints.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    media_kind: Mapped[MediaKind] = mapped_column(
        Enum(MediaKind, name="media_kind_enum"),
        nullable=False,
    )
    storage_provider: Mapped[str] = mapped_column(String(30), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    file_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    complaint: Mapped["Complaint"] = relationship("Complaint", back_populates="media_items")
    uploaded_by: Mapped["User"] = relationship("User")


class ComplaintAssignment(Base):
    """Append-only record of every staff assignment or reassignment (FR-04.4, BR-05)."""

    __tablename__ = "complaint_assignments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    complaint_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("complaints.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    assigned_to_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    assigned_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=func.clock_timestamp(),
        server_default=func.now(),
        nullable=False,
    )

    complaint: Mapped["Complaint"] = relationship("Complaint", back_populates="assignments")
    assigned_to: Mapped["User"] = relationship("User", foreign_keys=[assigned_to_id])
    assigned_by: Mapped["User"] = relationship("User", foreign_keys=[assigned_by_id])


class ComplaintEvent(Base):
    """Append-only chronological audit & lifecycle history entry (FR-05.4, FR-05.5, NFR-07)."""

    __tablename__ = "complaint_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    complaint_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("complaints.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_type: Mapped[ComplaintEventType] = mapped_column(
        Enum(ComplaintEventType, name="complaint_event_type_enum"),
        nullable=False,
    )
    from_status: Mapped[ComplaintStatus | None] = mapped_column(
        Enum(ComplaintStatus, name="complaint_status_enum", create_type=False),
        nullable=True,
    )
    to_status: Mapped[ComplaintStatus | None] = mapped_column(
        Enum(ComplaintStatus, name="complaint_status_enum", create_type=False),
        nullable=True,
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=func.clock_timestamp(),
        server_default=func.now(),
        index=True,
        nullable=False,
    )

    complaint: Mapped["Complaint"] = relationship("Complaint", back_populates="events")
    actor: Mapped["User | None"] = relationship("User")
