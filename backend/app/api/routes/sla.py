"""SLA evaluation trigger endpoints (`/api/v1/sla`, FR-07)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.sla import SlaEvaluationReportOut
from app.services.sla import run_sla_evaluation_cycle

router = APIRouter(prefix="/sla", tags=["SLA & Escalations"])


@router.post(
    "/evaluate",
    response_model=SlaEvaluationReportOut,
    summary="Trigger an immediate SLA approaching-deadline & escalation scan (FR-07)",
)
def trigger_sla_evaluation(
    _current_user: Annotated[
        User,
        Depends(
            require_roles(
                UserRole.DEPARTMENT_SUPERVISOR,
                UserRole.MUNICIPAL_ADMIN,
                UserRole.HIGHER_OFFICIAL,
            )
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> SlaEvaluationReportOut:
    return run_sla_evaluation_cycle(db)
