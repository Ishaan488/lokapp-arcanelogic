"""End-to-end automated tests for FR-04, FR-05, and FR-06:
- Department queue & staff workload isolation
- Supervisor assign/reassign with append-only `complaint_assignments` history
- Strict 7-state machine transitions & invalid jump rejection (`409`)
- Resolution submission with notes & evidence photo (`RESOLUTION_EVIDENCE`)
- Citizen reopen preserving full resolution history & re-resolution
- Mandatory rejection explanation (`BR-09`) & terminal state enforcement
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings

VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(api_client: TestClient, email: str, password: str = "Password@123") -> str:
    res = api_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _submit_garbage_complaint(api_client: TestClient, citizen_tok: str) -> dict:
    categories = {c["slug"]: c for c in api_client.get("/api/v1/categories").json()}
    res = api_client.post(
        "/api/v1/complaints",
        headers=_auth_header(citizen_tok),
        data={
            "title": "Uncollected garbage pile near market",
            "description": "Large garbage heap blocking the pedestrian sidewalk for 4 days.",
            "category_id": categories["garbage"]["id"],
            "latitude": "28.6150",
            "longitude": "77.2110",
            "address_landmark": "Sector 4 Market Gate 2",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_full_operational_lifecycle_reopen_and_reresolution(
    api_client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "STORAGE_PROVIDER", "local")
    monkeypatch.setattr(settings, "LOCAL_UPLOADS_DIR", str(tmp_path))

    citizen_tok = _login(api_client, "citizen@lokapp.in")
    sup_tok = _login(api_client, "sanitation.supervisor@lokapp.in")
    staff_tok = _login(api_client, "sanitation.staff@lokapp.in")

    created = _submit_garbage_complaint(api_client, citizen_tok)
    code = created["tracking_code"]
    assert created["status"] == "SUBMITTED"
    assert created["department"]["code"] == "SANITATION"

    # 1. Supervisor sees complaint in department queue & moves SUBMITTED -> UNDER_REVIEW
    queue = api_client.get("/api/v1/staff/complaints", headers=_auth_header(sup_tok))
    assert queue.status_code == 200
    assert any(item["tracking_code"] == code for item in queue.json())

    review_res = api_client.post(
        f"/api/v1/staff/complaints/{code}/status",
        headers=_auth_header(sup_tok),
        json={"to_status": "UNDER_REVIEW", "comment": "Initial inspection started."},
    )
    assert review_res.status_code == 200, review_res.text
    assert review_res.json()["status"] == "UNDER_REVIEW"

    # 2. Supervisor fetches department staff & assigns complaint
    staff_list = api_client.get("/api/v1/users/department-staff", headers=_auth_header(sup_tok))
    assert staff_list.status_code == 200
    sanitation_staff = next(
        m for m in staff_list.json() if m["email"] == "sanitation.staff@lokapp.in"
    )

    assign_res = api_client.post(
        f"/api/v1/staff/complaints/{code}/assign",
        headers=_auth_header(sup_tok),
        json={"staff_id": sanitation_staff["id"], "note": "Clear with morning waste truck."},
    )
    assert assign_res.status_code == 200, assign_res.text
    assigned = assign_res.json()
    assert assigned["status"] == "ASSIGNED"
    assert assigned["assigned_staff"]["id"] == sanitation_staff["id"]
    assert len(assigned["assignments"]) == 1

    # 3. Assigned staff sees complaint in /workload & cannot jump ASSIGNED -> RESOLVED (409)
    workload = api_client.get(
        "/api/v1/staff/complaints/workload",
        headers=_auth_header(staff_tok),
    )
    assert workload.status_code == 200
    assert any(item["tracking_code"] == code for item in workload.json())

    premature_resolve = api_client.post(
        f"/api/v1/staff/complaints/{code}/resolve",
        headers=_auth_header(staff_tok),
        data={"resolution_notes": "Attempted resolve before starting work."},
    )
    assert premature_resolve.status_code == 409

    # 4. Staff moves ASSIGNED -> IN_PROGRESS and then resolves with proof photo
    progress_res = api_client.post(
        f"/api/v1/staff/complaints/{code}/status",
        headers=_auth_header(staff_tok),
        json={"to_status": "IN_PROGRESS", "comment": "Crew reached site."},
    )
    assert progress_res.status_code == 200
    assert progress_res.json()["status"] == "IN_PROGRESS"

    resolve_res = api_client.post(
        f"/api/v1/staff/complaints/{code}/resolve",
        headers=_auth_header(staff_tok),
        data={"resolution_notes": "All garbage cleared and area disinfected."},
        files={"evidence_photo": ("after_cleanup.png", VALID_PNG_BYTES, "image/png")},
    )
    assert resolve_res.status_code == 200, resolve_res.text
    resolved = resolve_res.json()
    assert resolved["status"] == "RESOLVED"
    assert resolved["resolved_at"] is not None
    assert resolved["resolution_notes"] == "All garbage cleared and area disinfected."
    assert any(m["media_kind"] == "RESOLUTION_EVIDENCE" for m in resolved["media_items"])
    assert len(list((tmp_path / "resolutions").glob("*.png"))) == 1

    # 5. Citizen reviews resolution and reopens complaint; previous history stays intact
    citizen_view = api_client.get(
        f"/api/v1/complaints/mine/{code}",
        headers=_auth_header(citizen_tok),
    )
    assert citizen_view.status_code == 200
    assert citizen_view.json()["status"] == "RESOLVED"

    reopen_res = api_client.post(
        f"/api/v1/complaints/mine/{code}/reopen",
        headers=_auth_header(citizen_tok),
        json={"reason": "Debris behind the corner bin was still left uncollected."},
    )
    assert reopen_res.status_code == 200, reopen_res.text
    reopened = reopen_res.json()
    assert reopened["status"] == "REOPENED"
    assert reopened["resolved_at"] is None
    assert any(m["media_kind"] == "RESOLUTION_EVIDENCE" for m in reopened["media_items"])
    assert any(ev["event_type"] == "RESOLUTION_SUBMITTED" for ev in reopened["events"])

    # 6. Supervisor moves REOPENED -> IN_PROGRESS and resolves again
    resume_res = api_client.post(
        f"/api/v1/staff/complaints/{code}/status",
        headers=_auth_header(sup_tok),
        json={"to_status": "IN_PROGRESS", "comment": "Follow-up crew dispatched."},
    )
    assert resume_res.status_code == 200

    final_resolve = api_client.post(
        f"/api/v1/staff/complaints/{code}/resolve",
        headers=_auth_header(sup_tok),
        data={"resolution_notes": "Corner debris completely removed and verified."},
    )
    assert final_resolve.status_code == 200
    final_data = final_resolve.json()
    assert final_data["status"] == "RESOLVED"
    assert [ev["event_type"] for ev in final_data["events"]] == [
        "COMPLAINT_SUBMITTED",
        "DEPARTMENT_ROUTED",
        "STATUS_CHANGED",
        "STAFF_ASSIGNED",
        "STATUS_CHANGED",
        "RESOLUTION_SUBMITTED",
        "COMPLAINT_REOPENED",
        "STATUS_CHANGED",
        "RESOLUTION_SUBMITTED",
    ]


def test_department_isolation_and_rbac_boundaries(api_client: TestClient) -> None:
    citizen_tok = _login(api_client, "citizen@lokapp.in")
    san_sup_tok = _login(api_client, "sanitation.supervisor@lokapp.in")
    san_staff_tok = _login(api_client, "sanitation.staff@lokapp.in")
    roads_sup_tok = _login(api_client, "roads.supervisor@lokapp.in")
    admin_tok = _login(api_client, "admin@lokapp.in")

    created = _submit_garbage_complaint(api_client, citizen_tok)
    code = created["tracking_code"]

    # Find a ROADS staff member via Admin
    all_staff = api_client.get(
        "/api/v1/users/department-staff",
        headers=_auth_header(admin_tok),
    ).json()
    roads_staff = next(m for m in all_staff if m["email"] == "roads.staff@lokapp.in")
    san_staff = next(m for m in all_staff if m["email"] == "sanitation.staff@lokapp.in")

    # 1. Roads Supervisor cannot view or assign Sanitation complaint -> 403
    assert (
        api_client.get(
            f"/api/v1/staff/complaints/{code}",
            headers=_auth_header(roads_sup_tok),
        ).status_code
        == 403
    )
    assert (
        api_client.post(
            f"/api/v1/staff/complaints/{code}/assign",
            headers=_auth_header(roads_sup_tok),
            json={"staff_id": roads_staff["id"]},
        ).status_code
        == 403
    )

    # 2. Sanitation Supervisor cannot assign a ROADS staff member -> 400
    assert (
        api_client.post(
            f"/api/v1/staff/complaints/{code}/assign",
            headers=_auth_header(san_sup_tok),
            json={"staff_id": roads_staff["id"]},
        ).status_code
        == 400
    )

    # 3. Sanitation Staff cannot assign or reject -> 403
    assert (
        api_client.post(
            f"/api/v1/staff/complaints/{code}/assign",
            headers=_auth_header(san_staff_tok),
            json={"staff_id": san_staff["id"]},
        ).status_code
        == 403
    )
    assert (
        api_client.post(
            f"/api/v1/staff/complaints/{code}/reject",
            headers=_auth_header(san_staff_tok),
            json={"reason": "Staff should not be allowed to reject complaints."},
        ).status_code
        == 403
    )


def test_rejection_mandatory_reason_and_terminal_state_guards(
    api_client: TestClient,
) -> None:
    citizen_tok = _login(api_client, "citizen@lokapp.in")
    sup_tok = _login(api_client, "sanitation.supervisor@lokapp.in")

    created = _submit_garbage_complaint(api_client, citizen_tok)
    code = created["tracking_code"]

    # 1. Too-short rejection reason -> 422 (BR-09)
    short_reject = api_client.post(
        f"/api/v1/staff/complaints/{code}/reject",
        headers=_auth_header(sup_tok),
        json={"reason": "invalid"},
    )
    assert short_reject.status_code == 422

    # 2. Valid rejection reason -> 200 REJECTED with COMPLAINT_REJECTED audit event
    reason = "Duplicate test submission outside municipal boundary."
    reject_res = api_client.post(
        f"/api/v1/staff/complaints/{code}/reject",
        headers=_auth_header(sup_tok),
        json={"reason": reason},
    )
    assert reject_res.status_code == 200, reject_res.text
    rejected = reject_res.json()
    assert rejected["status"] == "REJECTED"
    assert rejected["rejection_reason"] == reason
    assert rejected["events"][-1]["event_type"] == "COMPLAINT_REJECTED"

    # 3. Terminal state guards: cannot assign, transition, or reopen a REJECTED complaint -> 409
    staff_list = api_client.get(
        "/api/v1/users/department-staff",
        headers=_auth_header(sup_tok),
    ).json()
    assert (
        api_client.post(
            f"/api/v1/staff/complaints/{code}/assign",
            headers=_auth_header(sup_tok),
            json={"staff_id": staff_list[0]["id"]},
        ).status_code
        == 409
    )
    assert (
        api_client.post(
            f"/api/v1/staff/complaints/{code}/status",
            headers=_auth_header(sup_tok),
            json={"to_status": "UNDER_REVIEW"},
        ).status_code
        == 409
    )
    assert (
        api_client.post(
            f"/api/v1/complaints/mine/{code}/reopen",
            headers=_auth_header(citizen_tok),
            json={"reason": "Trying to reopen a rejected complaint should fail."},
        ).status_code
        == 409
    )
