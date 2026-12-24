"""End-to-end tests for v0.2 Part 2 (FR-12 Admin Ops + v0.2 Governance Acceptance Gate):
- Admin RBAC enforcement (`403` for citizens and supervisors)
- Department, user/role, category mapping, and SLA rule CRUD + self-deactivation guard
- Immutable `admin_audit_logs` records for every administrative change
- End-to-end flow: Admin updates SLA rule -> new complaint gets updated deadline
  -> overdue complaint escalates automatically and notifies supervisor & citizen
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


def test_admin_crud_rbac_and_audit_logging(api_client: TestClient) -> None:
    citizen_tok = _login(api_client, "citizen@lokapp.in")
    sup_tok = _login(api_client, "sanitation.supervisor@lokapp.in")
    admin_tok = _login(api_client, "admin@lokapp.in")

    # 1. Non-admins are strictly forbidden from /api/v1/admin/*
    assert (
        api_client.get("/api/v1/admin/departments", headers=_auth_header(citizen_tok)).status_code
        == 403
    )
    assert (
        api_client.get("/api/v1/admin/departments", headers=_auth_header(sup_tok)).status_code
        == 403
    )

    # 2. Admin creates WATER department
    dept_res = api_client.post(
        "/api/v1/admin/departments",
        headers=_auth_header(admin_tok),
        json={
            "code": "water",
            "name": "Water Supply & Drainage",
            "description": "Handles pipe bursts, leakage, and waterlogging issues.",
        },
    )
    assert dept_res.status_code == 201, dept_res.text
    water_dept = dept_res.json()
    assert water_dept["code"] == "WATER"

    # 3. Admin creates supervisor & staff in WATER department
    sup_create = api_client.post(
        "/api/v1/admin/users",
        headers=_auth_header(admin_tok),
        json={
            "full_name": "Kavita Rao (Water Supervisor)",
            "email": "water.supervisor@lokapp.in",
            "phone": "9000000010",
            "password": "Password@123",
            "role": "DEPARTMENT_SUPERVISOR",
            "department_id": water_dept["id"],
        },
    )
    assert sup_create.status_code == 201, sup_create.text

    staff_create = api_client.post(
        "/api/v1/admin/users",
        headers=_auth_header(admin_tok),
        json={
            "full_name": "Arjun Mehta (Water Staff)",
            "email": "water.staff@lokapp.in",
            "password": "Password@123",
            "role": "MUNICIPAL_STAFF",
            "department_id": water_dept["id"],
        },
    )
    assert staff_create.status_code == 201, staff_create.text

    # 4. Admin creates category 'water-leak' mapped to WATER
    cat_res = api_client.post(
        "/api/v1/admin/categories",
        headers=_auth_header(admin_tok),
        json={
            "slug": "water-leak",
            "name": "Water Pipe Leakage",
            "description": "Broken water mains or continuous street leakage.",
            "default_department_id": water_dept["id"],
        },
    )
    assert cat_res.status_code == 201, cat_res.text
    water_cat = cat_res.json()
    assert water_cat["default_department"]["code"] == "WATER"

    # 5. Admin creates category-specific SLA rule (2h response / 8h resolution)
    rule_res = api_client.post(
        "/api/v1/admin/sla-rules",
        headers=_auth_header(admin_tok),
        json={
            "name": "Water Leak Emergency SLA",
            "category_id": water_cat["id"],
            "response_target_hours": 2,
            "resolution_target_hours": 8,
            "approaching_threshold_pct": 75,
            "escalate_to_supervisor": True,
            "escalate_to_official_after_hours": 6,
        },
    )
    assert rule_res.status_code == 201, rule_res.text

    # 6. Admin self-deactivation is prevented (400)
    me_admin = api_client.get("/api/v1/users/me", headers=_auth_header(admin_tok)).json()
    self_disable = api_client.patch(
        f"/api/v1/admin/users/{me_admin['id']}",
        headers=_auth_header(admin_tok),
        json={"is_active": False},
    )
    assert self_disable.status_code == 400

    # 7. Audit logs contain every administrative action
    logs_res = api_client.get("/api/v1/admin/audit-logs", headers=_auth_header(admin_tok))
    assert logs_res.status_code == 200
    actions = {log["action"] for log in logs_res.json()}
    assert {
        "DEPARTMENT_CREATED",
        "USER_ACCOUNT_CREATED",
        "CATEGORY_CREATED",
        "SLA_RULE_CREATED",
    }.issubset(actions)


def test_v02_end_to_end_admin_sla_update_and_auto_escalation(
    api_client: TestClient,
    db_session: Session,
) -> None:
    clear_console_emails()
    admin_tok = _login(api_client, "admin@lokapp.in")
    citizen_tok = _login(api_client, "citizen@lokapp.in")
    elec_sup_tok = _login(api_client, "electrical.supervisor@lokapp.in")

    # 1. Admin tightens Streetlights Default SLA to 10h resolution
    rules = api_client.get(
        "/api/v1/admin/sla-rules",
        headers=_auth_header(admin_tok),
    ).json()
    st_rule = next(r for r in rules if r["name"] == "Streetlights Default SLA")

    update_rule = api_client.patch(
        f"/api/v1/admin/sla-rules/{st_rule['id']}",
        headers=_auth_header(admin_tok),
        json={"resolution_target_hours": 10},
    )
    assert update_rule.status_code == 200, update_rule.text
    assert update_rule.json()["resolution_target_hours"] == 10

    # 2. Citizen submits new streetlight complaint -> receives 10h deadline
    categories = {c["slug"]: c for c in api_client.get("/api/v1/categories").json()}
    created = api_client.post(
        "/api/v1/complaints",
        headers=_auth_header(citizen_tok),
        data={
            "title": "Streetlight blackout at crossing",
            "description": "Main pedestrian crossing completely dark after sunset.",
            "category_id": categories["streetlights"]["id"],
            "latitude": "28.6200",
            "longitude": "77.2150",
            "address_landmark": "Crossing Gate 3",
        },
    )
    assert created.status_code == 201, created.text
    c_data = created.json()
    code = c_data["tracking_code"]

    created_dt = datetime.fromisoformat(c_data["created_at"].replace("Z", "+00:00")).astimezone(UTC)
    due_dt = datetime.fromisoformat(
        c_data["sla"]["resolution_due_at"].replace("Z", "+00:00")
    ).astimezone(UTC)
    target_hours = (due_dt - created_dt).total_seconds() / 3600.0
    assert 9.8 <= target_hours <= 10.2

    # 3. Overdue clock (+11h) triggers automatic Level 1 escalation + notifications + emails
    report = run_sla_evaluation_cycle(db_session, now=created_dt + timedelta(hours=11))
    assert report.level1_escalations >= 1

    sup_notifs = api_client.get(
        "/api/v1/notifications",
        headers=_auth_header(elec_sup_tok),
    ).json()
    assert any(
        n["kind"] == "SLA_BREACHED" and code in n["title"]
        for n in sup_notifs["items"]
    )

    cit_notifs = api_client.get(
        "/api/v1/notifications",
        headers=_auth_header(citizen_tok),
    ).json()
    assert any(
        n["kind"] == "SLA_BREACHED" and code in n["title"]
        for n in cit_notifs["items"]
    )

    assert any(
        e.to_email == "electrical.supervisor@lokapp.in" and code in e.subject
        for e in RECENT_CONSOLE_EMAILS
    )
    assert any(
        e.to_email == "citizen@lokapp.in" and code in e.subject
        for e in RECENT_CONSOLE_EMAILS
    )

    # Confirm audit log captured the SLA_RULE_UPDATED action
    audit_logs = api_client.get(
        "/api/v1/admin/audit-logs",
        headers=_auth_header(admin_tok),
        params={"action": "SLA_RULE_UPDATED"},
    ).json()
    assert len(audit_logs) >= 1
