"""SLA policy & escalation history tables (v0.2 — FR-07)."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.complaint import Complaint
    from app.models.department import Department


class SlaRule(Base, TimestampMixin):
    """Configurable response/resolution SLA target (category -> department -> global fallback)."""

    __tablename__ = "sla_rules"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("categories.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    response_target_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    resolution_target_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    approaching_threshold_pct: Mapped[int] = mapped_column(
        Integer,
        default=75,
        server_default="75",
        nullable=False,
    )
    escalate_to_supervisor: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
    )
    escalate_to_official_after_hours: Mapped[int | None] = mapped_column(
        Integer,
        default=24,
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
    )

    category: Mapped["Category | None"] = relationship("Category")
    department: Mapped["Department | None"] = relationship("Department")


class ComplaintEscalation(Base):
    """Append-only record of every automated SLA escalation (FR-07.8, BR-10)."""

    __tablename__ = "complaint_escalations"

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
    sla_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sla_rules.id", ondelete="SET NULL"),
        nullable=True,
    )
    from_level: Mapped[int] = mapped_column(Integer, nullable=False)
    to_level: Mapped[int] = mapped_column(Integer, nullable=False)
    escalated_to_role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role_enum", create_type=False),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=func.clock_timestamp(),
        server_default=func.now(),
        index=True,
        nullable=False,
    )

    complaint: Mapped["Complaint"] = relationship("Complaint", back_populates="escalations")
    sla_rule: Mapped["SlaRule | None"] = relationship("SlaRule")
