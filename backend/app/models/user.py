"""User accounts table (`users`) supporting all 5 LOK App RBAC roles."""

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.complaint import Complaint
    from app.models.department import Department


class User(Base, TimestampMixin):
    """Registered user (Citizen, Staff, Supervisor, Administrator, or Higher Official)."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role_enum"),
        default=UserRole.CITIZEN,
        index=True,
        nullable=False,
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    department: Mapped["Department | None"] = relationship(
        "Department",
        back_populates="users",
    )
    reported_complaints: Mapped[list["Complaint"]] = relationship(
        "Complaint",
        foreign_keys="Complaint.citizen_id",
        back_populates="citizen",
    )
    assigned_complaints: Mapped[list["Complaint"]] = relationship(
        "Complaint",
        foreign_keys="Complaint.assigned_staff_id",
        back_populates="assigned_staff",
    )
