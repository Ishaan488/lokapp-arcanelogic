"""Import all ORM models in one place so SQLAlchemy and Alembic discover every table."""

from app.db.base_class import Base
from app.models.category import Category
from app.models.complaint import (
    Complaint,
    ComplaintAssignment,
    ComplaintEvent,
    ComplaintMedia,
    complaint_tracking_seq,
)
from app.models.department import Department
from app.models.enums import (
    ComplaintEventType,
    ComplaintStatus,
    MediaKind,
    UserRole,
)
from app.models.user import User

__all__ = [
    "Base",
    "Category",
    "Complaint",
    "ComplaintAssignment",
    "ComplaintEvent",
    "ComplaintEventType",
    "ComplaintMedia",
    "ComplaintStatus",
    "Department",
    "MediaKind",
    "User",
    "UserRole",
    "complaint_tracking_seq",
]
