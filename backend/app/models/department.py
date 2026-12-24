"""Municipal Department table (`departments`)."""

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.complaint import Complaint
    from app.models.user import User


class Department(Base, TimestampMixin):
    """Represents a municipal department responsible for resolving civic issues."""

    __tablename__ = "departments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    users: Mapped[list["User"]] = relationship("User", back_populates="department")
    categories: Mapped[list["Category"]] = relationship(
        "Category",
        back_populates="default_department",
    )
    complaints: Mapped[list["Complaint"]] = relationship(
        "Complaint",
        back_populates="department",
    )
