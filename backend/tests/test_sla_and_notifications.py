"""End-to-end automated tests for v0.2 Part 1 (FR-07 & FR-09):
- Automatic SLA deadline assignment from configured category rules
- Event-driven in-app + console email notifications on submission, assignment, resolution
- Read / read-all endpoints and strict recipient isolation (`404`)
- Approaching deadline warning (idempotent, no duplicate spam)
- Level 1 (Supervisor) & Level 2 (Higher Official) overdue escalation & public timeline event
- On-demand `POST /api/v1/sla/evaluate` RBAC guard
"""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.email_sender import RECENT_CONSOLE_EMAILS, clear_console_emails
from app.services.sla import run_sla_evaluation_cycle


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(api_client: TestClient, email: str, password: str = "Password@123") -> str:
    res = api_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _submit_complaint(
    api_client: TestClient,
    citizen_tok: str,
    category_slug: str,
    title: str,
) -> dict:
    categories = {c["slug"]: c for c in api_client.get("/api/v1/categories").json()}
    res = api_client.post(
        "/api/v1/complaints",
        headers=_auth_header(citizen_tok),
        data={
            "title": title,
            "description": "Automated SLA and notification integration test complaint.",
            "category_id": categories[category_slug]["id"],
            "latitude": "28.6139",
            "longitude": "77.2090",
            "address_landmark": "Test Sector 1",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_sla_deadline_assignment_and_submission_notification(
    api_client: TestClient,
) -> None:
    clear_console_emails()
    citizen_tok = _login(api_client, "citizen@lokapp.in")

    created = _submit_complaint(
        api_client,
        citizen_tok,
        "garbage",
        "Overflowing garbage bin near bus stand",
    )
    sla = created["sla"]
    assert sla["sla_status"] == "ON_TRACK"
    assert sla["is_overdue"] is False
    assert sla["escalation_level"] == 0
    assert sla["response_due_at"] is not None
    assert sla["resolution_due_at"] is not None

    # Verify Garbage SLA rule (4h response / 24h resolution)
    created_dt = datetime.fromisoformat(created["created_at"].replace("Z", "+00:00"))
    resp_due = datetime.fromisoformat(sla["response_due_at"].replace("Z", "+00:00"))
    res_due = datetime.fromisoformat(sla["resolution_due_at"].replace("Z", "+00:00"))
    assert 3.8 <= (resp_due - created_dt).total_seconds() / 3600.0 <= 4.2
    assert 23.8 <= (res_due - created_dt).total_seconds() / 3600.0 <= 24.2

    # Citizen receives in-app notification + console email confirmation
    notif_res = api_client.get("/api/v1/notifications", headers=_auth_header(citizen_tok))
    assert notif_res.status_code == 200
    body = notif_res.json()
    assert body["unread_count"] >= 1
    submitted_notif = next(
        n for n in body["items"] if n["kind"] == "COMPLAINT_SUBMITTED"
    )
    assert submitted_notif["email_sent"] is True
    assert created["tracking_code"] in submitted_notif["title"]
    assert any(
        e.to_email == "citizen@lokapp.in" and created["tracking_code"] in e.subject
        for e in RECENT_CONSOLE_EMAILS
    )


def test_lifecycle_notifications_and_read_isolation(
    api_client: TestClient,
) -> None:
    clear_console_emails()
    citizen_tok = _login(api_client, "citizen@lokapp.in")
    sup_tok = _login(api_client, "sanitation.supervisor@lokapp.in")
    staff_tok = _login(api_client, "sanitation.staff@lokapp.in")

    created = _submit_complaint(
        api_client,
        citizen_tok,
        "garbage",
        "Waste pile near primary school entrance",
    )
    code = created["tracking_code"]

    # Assign staff -> sets first_responded_at, notifies staff & citizen
    staff_list = api_client.get(
        "/api/v1/users/department-staff",
        headers=_auth_header(sup_tok),
    ).json()
    san_staff = next(m for m in staff_list if m["email"] == "sanitation.staff@lokapp.in")

    assign_res = api_client.post(
        f"/api/v1/staff/complaints/{code}/assign",
        headers=_auth_header(sup_tok),
        json={"staff_id": san_staff["id"], "note": "Priority cleanup."},
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["sla"]["first_responded_at"] is not None

    staff_notifs = api_client.get(
        "/api/v1/notifications",
        headers=_auth_header(staff_tok),
    ).json()
    assert any(
        n["kind"] == "STAFF_ASSIGNED" and code in n["title"]
        for n in staff_notifs["items"]
    )

    # Progress & resolve -> citizen receives COMPLAINT_RESOLVED
    assert (
        api_client.post(
            f"/api/v1/staff/complaints/{code}/status",
            headers=_auth_header(staff_tok),
            json={"to_status": "IN_PROGRESS"},
        ).status_code
        == 200
    )
    assert (
        api_client.post(
            f"/api/v1/staff/complaints/{code}/resolve",
            headers=_auth_header(staff_tok),
            data={"resolution_notes": "School entrance waste fully cleared and washed."},
        ).status_code
        == 200
    )

    citizen_notifs = api_client.get(
        "/api/v1/notifications",
        headers=_auth_header(citizen_tok),
    ).json()
    assert any(
        n["kind"] == "COMPLAINT_RESOLVED" and code in n["title"]
        for n in citizen_notifs["items"]
    )

    # Staff cannot mark citizen's notification read (404)
    first_citizen_notif_id = citizen_notifs["items"][0]["id"]
    assert (
        api_client.post(
            f"/api/v1/notifications/{first_citizen_notif_id}/read",
            headers=_auth_header(staff_tok),
        ).status_code
        == 404
    )

    # Citizen marks one read, then marks all remaining read
    read_one = api_client.post(
        f"/api/v1/notifications/{first_citizen_notif_id}/read",
        headers=_auth_header(citizen_tok),
    )
    assert read_one.status_code == 200
    assert read_one.json()["is_read"] is True

    read_all = api_client.post(
        "/api/v1/notifications/read-all",
        headers=_auth_header(citizen_tok),
    )
    assert read_all.status_code == 200

    final_notifs = api_client.get(
        "/api/v1/notifications",
        headers=_auth_header(citizen_tok),
    ).json()
    assert final_notifs["unread_count"] == 0


def test_sla_approaching_level1_and_level2_escalations(
    api_client: TestClient,
    db_session: Session,
) -> None:
    clear_console_emails()
    citizen_tok = _login(api_client, "citizen@lokapp.in")
    elec_sup_tok = _login(api_client, "electrical.supervisor@lokapp.in")
    official_tok = _login(api_client, "official@lokapp.in")
    admin_tok = _login(api_client, "admin@lokapp.in")

    # Streetlights rule: 6h response / 36h resolution / 75% warning (27h) / +24h L2 (60h)
    created = _submit_complaint(
        api_client,
        citizen_tok,
        "streetlights",
        "Non-functional streetlights along park walkway",
    )
    code = created["tracking_code"]
    base_dt = datetime.fromisoformat(created["created_at"].replace("Z", "+00:00")).astimezone(UTC)

    # 1. Approaching deadline scan at +28h (~78% elapsed)
    warn_report = run_sla_evaluation_cycle(db_session, now=base_dt + timedelta(hours=28))
    assert warn_report.approaching_flagged >= 1
    assert warn_report.level1_escalations == 0

    sup_notifs = api_client.get(
        "/api/v1/notifications",
        headers=_auth_header(elec_sup_tok),
    ).json()
    assert any(
        n["kind"] == "SLA_APPROACHING" and code in n["title"]
        for n in sup_notifs["items"]
    )

    # Idempotent: re-running at +29h does NOT re-send approaching warning
    repeat_warn = run_sla_evaluation_cycle(db_session, now=base_dt + timedelta(hours=29))
    assert repeat_warn.approaching_flagged == 0

    # 2. Level 1 breach scan at +37h (1h overdue)
    l1_report = run_sla_evaluation_cycle(db_session, now=base_dt + timedelta(hours=37))
    assert l1_report.level1_escalations >= 1

    sup_breach = api_client.get(
        "/api/v1/notifications",
        headers=_auth_header(elec_sup_tok),
    ).json()
    assert any(
        n["kind"] == "SLA_BREACHED" and "Level 1" in n["title"] and code in n["title"]
        for n in sup_breach["items"]
    )
    cit_breach = api_client.get(
        "/api/v1/notifications",
        headers=_auth_header(citizen_tok),
    ).json()
    assert any(
        n["kind"] == "SLA_BREACHED" and code in n["title"]
        for n in cit_breach["items"]
    )

    staff_detail = api_client.get(
        f"/api/v1/staff/complaints/{code}",
        headers=_auth_header(elec_sup_tok),
    ).json()
    assert staff_detail["sla"]["escalation_level"] == 1
    assert len(staff_detail["escalations"]) == 1
    assert staff_detail["escalations"][0]["escalated_to_role"] == "DEPARTMENT_SUPERVISOR"
    assert any(ev["event_type"] == "SLA_ESCALATED" for ev in staff_detail["events"])

    # Public detail exposes escalation status & event with zero PII
    pub_detail = api_client.get(f"/api/v1/public/complaints/{code}").json()
    assert pub_detail["sla"]["escalation_level"] == 1
    assert any(ev["event_type"] == "SLA_ESCALATED" for ev in pub_detail["events"])

    # 3. Level 2 escalation scan at +62h (> 36h + 24h)
    l2_report = run_sla_evaluation_cycle(db_session, now=base_dt + timedelta(hours=62))
    assert l2_report.level2_escalations >= 1

    for leadership_tok in (official_tok, admin_tok):
        lead_notifs = api_client.get(
            "/api/v1/notifications",
            headers=_auth_header(leadership_tok),
        ).json()
        assert any(
            n["kind"] == "SLA_BREACHED" and "Level 2" in n["title"] and code in n["title"]
            for n in lead_notifs["items"]
        )

    staff_detail_l2 = api_client.get(
        f"/api/v1/staff/complaints/{code}",
        headers=_auth_header(elec_sup_tok),
    ).json()
    assert staff_detail_l2["sla"]["escalation_level"] == 2
    assert len(staff_detail_l2["escalations"]) == 2
    assert staff_detail_l2["escalations"][1]["escalated_to_role"] == "HIGHER_OFFICIAL"

    # 4. On-demand /api/v1/sla/evaluate endpoint RBAC check
    assert (
        api_client.post("/api/v1/sla/evaluate", headers=_auth_header(citizen_tok)).status_code
        == 403
    )
    eval_res = api_client.post("/api/v1/sla/evaluate", headers=_auth_header(elec_sup_tok))
    assert eval_res.status_code == 200
    assert eval_res.json()["evaluated_count"] >= 1
