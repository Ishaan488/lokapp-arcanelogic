"""Domain enums used across database tables and Pydantic schemas."""

from enum import StrEnum


class UserRole(StrEnum):
    """User roles defined in FRS Section 3."""

    CITIZEN = "CITIZEN"
    MUNICIPAL_STAFF = "MUNICIPAL_STAFF"
    DEPARTMENT_SUPERVISOR = "DEPARTMENT_SUPERVISOR"
    MUNICIPAL_ADMIN = "MUNICIPAL_ADMIN"
    HIGHER_OFFICIAL = "HIGHER_OFFICIAL"


class ComplaintStatus(StrEnum):
    """The 7 complaint lifecycle statuses defined in FR-05.2."""

    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    REOPENED = "REOPENED"
    REJECTED = "REJECTED"


class MediaKind(StrEnum):
    """Separates citizen issue photos from staff repair proof photos."""

    REPORT_EVIDENCE = "REPORT_EVIDENCE"
    RESOLUTION_EVIDENCE = "RESOLUTION_EVIDENCE"


class ComplaintEventType(StrEnum):
    """Types of immutable audit events stored in `complaint_events`."""

    COMPLAINT_SUBMITTED = "COMPLAINT_SUBMITTED"
    DEPARTMENT_ROUTED = "DEPARTMENT_ROUTED"
    STATUS_CHANGED = "STATUS_CHANGED"
    STAFF_ASSIGNED = "STAFF_ASSIGNED"
    STAFF_REASSIGNED = "STAFF_REASSIGNED"
    RESOLUTION_SUBMITTED = "RESOLUTION_SUBMITTED"
    COMPLAINT_REOPENED = "COMPLAINT_REOPENED"
    COMPLAINT_REJECTED = "COMPLAINT_REJECTED"
