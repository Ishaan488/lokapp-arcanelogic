"""End-to-end v0.1 Core Spine acceptance test (Section 7):
Citizen submits pothole complaint with photo & GPS pin
  -> auto-routed to ROADS department with LOK-YYYY-NNNNN ID
  -> Roads Supervisor reviews & assigns Roads Staff
  -> Roads Staff checks /workload, starts work, resolves with proof photo
  -> Citizen reviews resolution & full timeline
  -> Unauthenticated public user views complaint & timeline with zero PII leaked.
"""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings

VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
FORBIDDEN_PUBLIC_KEYS = {
    "citizen_id",
    "reporter",
    "assigned_staff",
    "assigned_staff_id",
    "assignments",
    "actor",
    "actor_id",
    "uploaded_by_id",
    "storage_key",
}


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(api_client: TestClient, email: str, password: str = "Password@123") -> str:
    res = api_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _collect_keys(obj: object) -> set[str]:
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(k)
            keys.update(_collect_keys(v))
    elif isinstance(obj, list):
        for item in obj:
            keys.update(_collect_keys(item))
    return keys


def test_v01_complete_report_to_resolution_spine(
    api_client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "STORAGE_PROVIDER", "local")
    monkeypatch.setattr(settings, "LOCAL_UPLOADS_DIR", str(tmp_path))

    # 1. Citizen logs in & submits a pothole complaint with photo + exact GPS
    citizen_tok = _login(api_client, "citizen@lokapp.in")
    categories = {c["slug"]: c for c in api_client.get("/api/v1/categories").json()}

    submit_res = api_client.post(
        "/api/v1/complaints",
        headers=_auth_header(citizen_tok),
        data={
            "title": "Large pothole near India Gate roundabout",
            "description": "Deep crater in the outer lane creating a hazard for two-wheelers.",
            "category_id": categories["potholes"]["id"],
            "latitude": "28.612912",
            "longitude": "77.229509",
            "address_landmark": "India Gate Outer Circle",
        },
        files={"photo": ("pothole_report.png", VALID_PNG_BYTES, "image/png")},
    )
    assert submit_res.status_code == 201, submit_res.text
    created = submit_res.json()
    code = created["tracking_code"]
    assert re.match(r"^LOK-\d{4}-\d{5}$", code)
    assert created["department"]["code"] == "ROADS"
    assert created["status"] == "SUBMITTED"

    # 2. Roads Supervisor reviews queue, marks UNDER_REVIEW, and assigns Roads Staff
    roads_sup_tok = _login(api_client, "roads.supervisor@lokapp.in")
    sup_queue = api_client.get("/api/v1/staff/complaints", headers=_auth_header(roads_sup_tok))
    assert sup_queue.status_code == 200
    assert any(item["tracking_code"] == code for item in sup_queue.json())

    review_res = api_client.post(
        f"/api/v1/staff/complaints/{code}/status",
        headers=_auth_header(roads_sup_tok),
        json={"to_status": "UNDER_REVIEW", "comment": "Queued for road inspection."},
    )
    assert review_res.status_code == 200

    roads_staff_list = api_client.get(
        "/api/v1/users/department-staff",
        headers=_auth_header(roads_sup_tok),
    ).json()
    roads_staff = next(m for m in roads_staff_list if m["email"] == "roads.staff@lokapp.in")

    assign_res = api_client.post(
        f"/api/v1/staff/complaints/{code}/assign",
        headers=_auth_header(roads_sup_tok),
        json={"staff_id": roads_staff["id"], "note": "Patch with hot-mix asphalt crew."},
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["status"] == "ASSIGNED"

    # 3. Roads Staff checks /workload, starts work, and resolves with proof photo
    roads_staff_tok = _login(api_client, "roads.staff@lokapp.in")
    workload = api_client.get(
        "/api/v1/staff/complaints/workload",
        headers=_auth_header(roads_staff_tok),
    )
    assert workload.status_code == 200
    assert any(item["tracking_code"] == code for item in workload.json())

    assert (
        api_client.post(
            f"/api/v1/staff/complaints/{code}/status",
            headers=_auth_header(roads_staff_tok),
            json={"to_status": "IN_PROGRESS", "comment": "Repair team on site."},
        ).status_code
        == 200
    )

    resolve_res = api_client.post(
        f"/api/v1/staff/complaints/{code}/resolve",
        headers=_auth_header(roads_staff_tok),
        data={"resolution_notes": "Pothole filled, leveled, and road reopened safely."},
        files={"evidence_photo": ("pothole_fixed.png", VALID_PNG_BYTES, "image/png")},
    )
    assert resolve_res.status_code == 200, resolve_res.text
    assert resolve_res.json()["status"] == "RESOLVED"

    # 4. Citizen views own complaint and sees full timeline + both evidence photos
    citizen_detail = api_client.get(
        f"/api/v1/complaints/mine/{code}",
        headers=_auth_header(citizen_tok),
    )
    assert citizen_detail.status_code == 200
    c_data = citizen_detail.json()
    assert c_data["status"] == "RESOLVED"
    assert c_data["resolution_notes"] == "Pothole filled, leveled, and road reopened safely."
    assert {m["media_kind"] for m in c_data["media_items"]} == {
        "REPORT_EVIDENCE",
        "RESOLUTION_EVIDENCE",
    }

    # 5. Unauthenticated public user views feed & detail with ZERO PII leaked
    public_list = api_client.get("/api/v1/public/complaints")
    assert public_list.status_code == 200
    assert any(item["tracking_code"] == code for item in public_list.json()["items"])

    public_detail = api_client.get(f"/api/v1/public/complaints/{code}")
    assert public_detail.status_code == 200
    p_data = public_detail.json()
    assert p_data["status"] == "RESOLVED"
    assert p_data["latitude"] == 28.613
    assert p_data["longitude"] == 77.23
    assert {m["media_kind"] for m in p_data["media_items"]} == {
        "REPORT_EVIDENCE",
        "RESOLUTION_EVIDENCE",
    }
    assert [ev["event_type"] for ev in p_data["events"]] == [
        "COMPLAINT_SUBMITTED",
        "DEPARTMENT_ROUTED",
        "STATUS_CHANGED",
        "STAFF_ASSIGNED",
        "STATUS_CHANGED",
        "RESOLUTION_SUBMITTED",
    ]

    for payload in (public_list.json(), p_data):
        raw = json.dumps(payload)
        assert "citizen@lokapp.in" not in raw
        assert "Aarav Sharma" not in raw
        assert "9000000001" not in raw
        assert "roads.staff@lokapp.in" not in raw
        assert "Kiran Patel" not in raw
        assert "roads.supervisor@lokapp.in" not in raw
        assert "Vikram Singh" not in raw
        assert not (_collect_keys(payload) & FORBIDDEN_PUBLIC_KEYS)
