"""Pydantic schemas for SLA targets, status computation & escalation history (FR-07)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import SlaState, UserRole


class ComplaintSlaInfoOut(BaseModel):
    """Real-time SLA deadline & breach status displayed across complaint views (FR-07.9)."""

    sla_status: SlaState
    response_due_at: datetime | None = None
    resolution_due_at: datetime | None = None
    first_responded_at: datetime | None = None
    is_overdue: bool
    remaining_hours: float | None = None
    overdue_hours: float | None = None
    escalation_level: int = 0


class ComplaintEscalationOut(BaseModel):
    """Append-only SLA escalation record (FR-07.8, BR-10)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    from_level: int
    to_level: int
    escalated_to_role: UserRole
    reason: str
    created_at: datetime


class SlaEvaluationReportOut(BaseModel):
    """Summary returned after running an SLA approaching/escalation evaluation scan."""

    evaluated_count: int
    approaching_flagged: int
    level1_escalations: int
    level2_escalations: int
