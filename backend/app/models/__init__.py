"""Import all ORM models in one place so SQLAlchemy and Alembic discover every table."""

from app.db.base_class import Base
from app.models.admin_audit import AdminAuditLog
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
    NotificationKind,
    SlaState,
    UserRole,
)
from app.models.notification import Notification
from app.models.sla import ComplaintEscalation, SlaRule
from app.models.user import User

__all__ = [
    "AdminAuditLog",
    "Base",
    "Category",
    "Complaint",
    "ComplaintAssignment",
    "ComplaintEscalation",
    "ComplaintEvent",
    "ComplaintEventType",
    "ComplaintMedia",
    "ComplaintStatus",
    "Department",
    "MediaKind",
    "Notification",
    "NotificationKind",
    "SlaRule",
    "SlaState",
    "User",
    "UserRole",
    "complaint_tracking_seq",
]
