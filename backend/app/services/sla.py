"""SLA Deadline Calculation, Status Evaluation & Auto-Escalation Engine (v0.2 — FR-07).

Rule precedence (most specific wins):
  1. Active rule matching `category_id`
  2. Active rule matching `department_id` (with `category_id IS NULL`)
  3. Active global fallback rule (`category_id IS NULL` AND `department_id IS NULL`)
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.complaint import Complaint, ComplaintEvent
from app.models.enums import (
    ComplaintEventType,
    ComplaintStatus,
    NotificationKind,
    SlaState,
    UserRole,
)
from app.models.sla import ComplaintEscalation, SlaRule
from app.schemas.sla import ComplaintSlaInfoOut, SlaEvaluationReportOut
from app.services.notifications import (
    deliver_emails_for_notifications,
    notify_department_supervisors,
    notify_higher_officials_and_admins,
    queue_notification,
)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def resolve_applicable_sla_rule(
    db: Session,
    *,
    category_id: uuid.UUID,
    department_id: uuid.UUID,
) -> SlaRule | None:
    """Find the most specific active SLA rule for a complaint (BR-06)."""
    # 1. Category-specific rule
    rule = db.scalar(
        select(SlaRule).where(
            SlaRule.category_id == category_id,
            SlaRule.is_active.is_(True),
        )
    )
    if rule is not None:
        return rule

    # 2. Department-wide rule
    rule = db.scalar(
        select(SlaRule).where(
            SlaRule.department_id == department_id,
            SlaRule.category_id.is_(None),
            SlaRule.is_active.is_(True),
        )
    )
    if rule is not None:
        return rule

    # 3. Global fallback rule
    return db.scalar(
        select(SlaRule).where(
            SlaRule.category_id.is_(None),
            SlaRule.department_id.is_(None),
            SlaRule.is_active.is_(True),
        )
    )


def apply_sla_to_complaint(
    db: Session,
    complaint: Complaint,
    *,
    base_time: datetime | None = None,
) -> SlaRule | None:
    """Calculate and stamp response/resolution SLA deadlines on a complaint (FR-07.3)."""
    rule = resolve_applicable_sla_rule(
        db,
        category_id=complaint.category_id,
        department_id=complaint.department_id,
    )
    if rule is None:
        return None

    anchor = _as_utc(base_time or datetime.now(UTC))
    complaint.sla_rule_id = rule.id
    complaint.response_due_at = anchor + timedelta(hours=rule.response_target_hours)
    complaint.resolution_due_at = anchor + timedelta(hours=rule.resolution_target_hours)
    complaint.sla_approaching_notified_at = None
    complaint.sla_breached_at = None
    return rule


def compute_complaint_sla_info(
    complaint: Complaint,
    *,
    now: datetime | None = None,
) -> ComplaintSlaInfoOut:
    """Compute live SLA state, remaining hours, and overdue hours for display (FR-07.9)."""
    eval_now = _as_utc(now or datetime.now(UTC))

    if complaint.status == ComplaintStatus.REJECTED:
        return ComplaintSlaInfoOut(
            sla_status=SlaState.EXEMPT,
            response_due_at=complaint.response_due_at,
            resolution_due_at=complaint.resolution_due_at,
            first_responded_at=complaint.first_responded_at,
            is_overdue=False,
            remaining_hours=None,
            overdue_hours=None,
            escalation_level=complaint.escalation_level,
        )

    if complaint.resolution_due_at is None:
        return ComplaintSlaInfoOut(
            sla_status=SlaState.EXEMPT,
            response_due_at=complaint.response_due_at,
            resolution_due_at=None,
            first_responded_at=complaint.first_responded_at,
            is_overdue=False,
            remaining_hours=None,
            overdue_hours=None,
            escalation_level=complaint.escalation_level,
        )

    due_at = _as_utc(complaint.resolution_due_at)

    if complaint.status == ComplaintStatus.RESOLVED and complaint.resolved_at is not None:
        resolved_at = _as_utc(complaint.resolved_at)
        diff_hours = (due_at - resolved_at).total_seconds() / 3600.0
        if diff_hours >= 0:
            return ComplaintSlaInfoOut(
                sla_status=SlaState.MET,
                response_due_at=complaint.response_due_at,
                resolution_due_at=complaint.resolution_due_at,
                first_responded_at=complaint.first_responded_at,
                is_overdue=False,
                remaining_hours=round(diff_hours, 1),
                overdue_hours=0.0,
                escalation_level=complaint.escalation_level,
            )
        return ComplaintSlaInfoOut(
            sla_status=SlaState.BREACHED_RESOLVED,
            response_due_at=complaint.response_due_at,
            resolution_due_at=complaint.resolution_due_at,
            first_responded_at=complaint.first_responded_at,
            is_overdue=True,
            remaining_hours=0.0,
            overdue_hours=round(abs(diff_hours), 1),
            escalation_level=complaint.escalation_level,
        )

    # Active (non-terminal) complaint
    seconds_remaining = (due_at - eval_now).total_seconds()
    if seconds_remaining < 0:
        return ComplaintSlaInfoOut(
            sla_status=SlaState.OVERDUE,
            response_due_at=complaint.response_due_at,
            resolution_due_at=complaint.resolution_due_at,
            first_responded_at=complaint.first_responded_at,
            is_overdue=True,
            remaining_hours=0.0,
            overdue_hours=round(abs(seconds_remaining) / 3600.0, 1),
            escalation_level=complaint.escalation_level,
        )

    # Check approaching deadline percentage (default 75% elapsed)
    threshold_pct = (
        complaint.sla_rule.approaching_threshold_pct
        if complaint.sla_rule is not None
        else 75
    )
    created_at = _as_utc(complaint.created_at)
    # Use total SLA window between `created_at` and `due_at`
    total_window = max(1.0, (due_at - created_at).total_seconds())
    # If reopened, anchor window from `sla_rule.resolution_target_hours` when available
    if complaint.sla_rule is not None:
        rule_window = complaint.sla_rule.resolution_target_hours * 3600.0
        if total_window < rule_window * 0.9 or total_window > rule_window * 1.1:
            total_window = rule_window

    elapsed_pct = ((total_window - seconds_remaining) / total_window) * 100.0
    state = (
        SlaState.APPROACHING_DEADLINE
        if elapsed_pct >= threshold_pct
        else SlaState.ON_TRACK
    )

    return ComplaintSlaInfoOut(
        sla_status=state,
        response_due_at=complaint.response_due_at,
        resolution_due_at=complaint.resolution_due_at,
        first_responded_at=complaint.first_responded_at,
        is_overdue=False,
        remaining_hours=round(seconds_remaining / 3600.0, 1),
        overdue_hours=0.0,
        escalation_level=complaint.escalation_level,
    )


def run_sla_evaluation_cycle(
    db: Session,
    *,
    now: datetime | None = None,
) -> SlaEvaluationReportOut:
    """Scan all active complaints for approaching deadlines & SLA escalations (FR-07.4–FR-07.8)."""
    eval_now = _as_utc(now or datetime.now(UTC))

    active_complaints = db.scalars(
        select(Complaint)
        .options(
            joinedload(Complaint.sla_rule),
            joinedload(Complaint.citizen),
            joinedload(Complaint.assigned_staff),
            joinedload(Complaint.department),
        )
        .where(
            Complaint.status.notin_((ComplaintStatus.RESOLVED, ComplaintStatus.REJECTED)),
            Complaint.resolution_due_at.is_not(None),
        )
    ).all()

    approaching_flagged = 0
    level1_escalations = 0
    level2_escalations = 0
    queued_emails = []

    for complaint in active_complaints:
        due_at = _as_utc(complaint.resolution_due_at)  # type: ignore[arg-type]
        rule = complaint.sla_rule
        threshold_pct = rule.approaching_threshold_pct if rule is not None else 75

        total_window = (
            rule.resolution_target_hours * 3600.0
            if rule is not None
            else max(1.0, (due_at - _as_utc(complaint.created_at)).total_seconds())
        )
        seconds_remaining = (due_at - eval_now).total_seconds()

        # 1. Approaching deadline warning (fired once per SLA window)
        if seconds_remaining >= 0:
            elapsed_pct = ((total_window - seconds_remaining) / max(1.0, total_window)) * 100.0
            if elapsed_pct >= threshold_pct and complaint.sla_approaching_notified_at is None:
                complaint.sla_approaching_notified_at = eval_now
                approaching_flagged += 1
                hrs_left = round(seconds_remaining / 3600.0, 1)
                msg = (
                    f"Complaint {complaint.tracking_code} ('{complaint.title}') is approaching "
                    f"its SLA resolution deadline ({hrs_left}h remaining)."
                )
                queued_emails.extend(
                    notify_department_supervisors(
                        db,
                        department_id=complaint.department_id,
                        kind=NotificationKind.SLA_APPROACHING,
                        title=f"SLA Warning: {complaint.tracking_code}",
                        message=msg,
                        complaint_id=complaint.id,
                    )
                )
                if complaint.assigned_staff is not None and complaint.assigned_staff.is_active:
                    queued_emails.append(
                        queue_notification(
                            db,
                            recipient=complaint.assigned_staff,
                            kind=NotificationKind.SLA_APPROACHING,
                            title=f"SLA Warning: {complaint.tracking_code}",
                            message=msg,
                            complaint_id=complaint.id,
                        )
                    )
            continue

        # 2. Overdue -> Level 1 Escalation to Department Supervisor
        should_escalate_sup = rule.escalate_to_supervisor if rule is not None else True
        if should_escalate_sup and complaint.escalation_level < 1:
            overdue_hrs = round(abs(seconds_remaining) / 3600.0, 1)
            reason = (
                f"SLA resolution target breached ({overdue_hrs}h overdue). "
                "Escalated to Department Supervisor (Level 1)."
            )
            complaint.escalation_level = 1
            complaint.sla_breached_at = eval_now
            level1_escalations += 1

            db.add(
                ComplaintEscalation(
                    complaint_id=complaint.id,
                    sla_rule_id=complaint.sla_rule_id,
                    from_level=0,
                    to_level=1,
                    escalated_to_role=UserRole.DEPARTMENT_SUPERVISOR,
                    reason=reason,
                )
            )
            db.add(
                ComplaintEvent(
                    complaint_id=complaint.id,
                    actor_id=None,
                    event_type=ComplaintEventType.SLA_ESCALATED,
                    from_status=complaint.status,
                    to_status=complaint.status,
                    comment=reason,
                    is_public=True,
                )
            )

            queued_emails.extend(
                notify_department_supervisors(
                    db,
                    department_id=complaint.department_id,
                    kind=NotificationKind.SLA_BREACHED,
                    title=f"SLA Breached (Level 1): {complaint.tracking_code}",
                    message=f"{complaint.tracking_code} ('{complaint.title}') — {reason}",
                    complaint_id=complaint.id,
                )
            )
            queued_emails.append(
                queue_notification(
                    db,
                    recipient=complaint.citizen,
                    kind=NotificationKind.SLA_BREACHED,
                    title=f"Update: Delay on {complaint.tracking_code}",
                    message=(
                        f"Your complaint {complaint.tracking_code} has passed its target resolution "
                        "time and has been escalated to the department supervisor for priority action."
                    ),
                    complaint_id=complaint.id,
                )
            )

        # 3. Severely Overdue -> Level 2 Escalation to Higher Officials & Admins
        official_after_hrs = (
            rule.escalate_to_official_after_hours if rule is not None else 24
        )
        if (
            official_after_hrs is not None
            and complaint.escalation_level == 1
            and eval_now >= due_at + timedelta(hours=official_after_hrs)
        ):
            overdue_hrs = round(abs(seconds_remaining) / 3600.0, 1)
            reason = (
                f"Complaint remains unresolved {overdue_hrs}h past its SLA deadline "
                f"(exceeded +{official_after_hrs}h escalation window). "
                "Escalated to Higher Officials (Level 2)."
            )
            complaint.escalation_level = 2
            level2_escalations += 1

            db.add(
                ComplaintEscalation(
                    complaint_id=complaint.id,
                    sla_rule_id=complaint.sla_rule_id,
                    from_level=1,
                    to_level=2,
                    escalated_to_role=UserRole.HIGHER_OFFICIAL,
                    reason=reason,
                )
            )
            db.add(
                ComplaintEvent(
                    complaint_id=complaint.id,
                    actor_id=None,
                    event_type=ComplaintEventType.SLA_ESCALATED,
                    from_status=complaint.status,
                    to_status=complaint.status,
                    comment=reason,
                    is_public=True,
                )
            )

            queued_emails.extend(
                notify_higher_officials_and_admins(
                    db,
                    kind=NotificationKind.SLA_BREACHED,
                    title=f"SLA Escalation (Level 2): {complaint.tracking_code}",
                    message=f"{complaint.tracking_code} ('{complaint.title}') — {reason}",
                    complaint_id=complaint.id,
                )
            )

    if approaching_flagged or level1_escalations or level2_escalations:
        db.commit()
        deliver_emails_for_notifications(db, queued_emails)

    return SlaEvaluationReportOut(
        evaluated_count=len(active_complaints),
        approaching_flagged=approaching_flagged,
        level1_escalations=level1_escalations,
        level2_escalations=level2_escalations,
    )
