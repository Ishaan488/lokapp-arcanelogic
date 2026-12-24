"""End-to-end automated tests for FR-08, FR-05.7, BR-07, and NFR-04:
- Unauthenticated public complaint browsing & chronological progress timeline
- Zero PII leakage (no citizen/staff names, emails, phones, or internal foreign keys)
- Approximate location rounding (3 decimal places) in public responses
- Keyword search, category/status filters, and PostGIS ST_DWithin radius search
- Public departments listing
"""

import json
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


def _collect_all_keys(obj: object) -> set[str]:
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(k)
            keys.update(_collect_all_keys(v))
    elif isinstance(obj, list):
        for item in obj:
            keys.update(_collect_all_keys(item))
    return keys


def test_public_browsing_coordinate_rounding_and_zero_pii_leakage(
    api_client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "STORAGE_PROVIDER", "local")
    monkeypatch.setattr(settings, "LOCAL_UPLOADS_DIR", str(tmp_path))

    categories = {c["slug"]: c for c in api_client.get("/api/v1/categories").json()}
    citizen_tok = _login(api_client, "citizen@lokapp.in")
    sup_tok = _login(api_client, "sanitation.supervisor@lokapp.in")
    staff_tok = _login(api_client, "sanitation.staff@lokapp.in")

    # Citizen submits complaint with precise 6-decimal GPS coordinates and photo
    create_res = api_client.post(
        "/api/v1/complaints",
        headers=_auth_header(citizen_tok),
        data={
            "title": "Overflowing waste bin near park",
            "description": "Community garbage bin overflowing onto the footpath since Monday.",
            "category_id": categories["garbage"]["id"],
            "latitude": "28.613948",
            "longitude": "77.209021",
            "address_landmark": "Central Park North Gate",
        },
        files={"photo": ("issue.png", VALID_PNG_BYTES, "image/png")},
    )
    assert create_res.status_code == 201, create_res.text
    code = create_res.json()["tracking_code"]

    # Supervisor assigns staff -> staff starts -> staff resolves with proof photo
    staff_list = api_client.get(
        "/api/v1/users/department-staff",
        headers=_auth_header(sup_tok),
    ).json()
    san_staff = next(m for m in staff_list if m["email"] == "sanitation.staff@lokapp.in")

    assert (
        api_client.post(
            f"/api/v1/staff/complaints/{code}/assign",
            headers=_auth_header(sup_tok),
            json={"staff_id": san_staff["id"], "note": "Assigned to morning sanitation crew."},
        ).status_code
        == 200
    )
    assert (
        api_client.post(
            f"/api/v1/staff/complaints/{code}/status",
            headers=_auth_header(staff_tok),
            json={"to_status": "IN_PROGRESS", "comment": "Cleanup truck has arrived."},
        ).status_code
        == 200
    )
    assert (
        api_client.post(
            f"/api/v1/staff/complaints/{code}/resolve",
            headers=_auth_header(staff_tok),
            data={"resolution_notes": "Bin emptied and surrounding lane cleaned."},
            files={"evidence_photo": ("resolved.png", VALID_PNG_BYTES, "image/png")},
        ).status_code
        == 200
    )

    # Call public endpoints WITHOUT any Authorization header
    list_res = api_client.get("/api/v1/public/complaints")
    assert list_res.status_code == 200, list_res.text
    list_data = list_res.json()
    assert list_data["total"] >= 1
    public_item = next(item for item in list_data["items"] if item["tracking_code"] == code)
    assert public_item["latitude"] == 28.614
    assert public_item["longitude"] == 77.209
    assert public_item["elapsed_hours"] >= 0.0

    detail_res = api_client.get(f"/api/v1/public/complaints/{code}")
    assert detail_res.status_code == 200, detail_res.text
    detail_data = detail_res.json()
    assert detail_data["latitude"] == 28.614
    assert detail_data["longitude"] == 77.209
    assert detail_data["elapsed_hours"] >= 0.0
    assert {m["media_kind"] for m in detail_data["media_items"]} == {
        "REPORT_EVIDENCE",
        "RESOLUTION_EVIDENCE",
    }
    assert [ev["event_type"] for ev in detail_data["events"]] == [
        "COMPLAINT_SUBMITTED",
        "DEPARTMENT_ROUTED",
        "STAFF_ASSIGNED",
        "STATUS_CHANGED",
        "RESOLUTION_SUBMITTED",
    ]

    # Strict PII & forbidden key verification across BOTH list & detail responses
    for payload in (list_data, detail_data):
        raw = json.dumps(payload)
        assert "citizen@lokapp.in" not in raw
        assert "9000000001" not in raw
        assert "Aarav Sharma" not in raw
        assert "Rohan Das" not in raw
        assert "sanitation.staff@lokapp.in" not in raw
        present_forbidden = _collect_all_keys(payload) & FORBIDDEN_PUBLIC_KEYS
        assert not present_forbidden, f"Leaked forbidden keys: {present_forbidden}"


def test_public_search_filters_and_postgis_radius_query(api_client: TestClient) -> None:
    categories = {c["slug"]: c for c in api_client.get("/api/v1/categories").json()}
    citizen_tok = _login(api_client, "citizen@lokapp.in")

    # Complaint A: Connaught Place (Central Delhi)
    comp_a = api_client.post(
        "/api/v1/complaints",
        headers=_auth_header(citizen_tok),
        data={
            "title": "Broken asphalt at Rajiv Chowk",
            "description": "Wide pothole causing congestion near metro exit gate.",
            "category_id": categories["potholes"]["id"],
            "latitude": "28.6315",
            "longitude": "77.2167",
            "address_landmark": "Rajiv Chowk Block B",
        },
    ).json()

    # Complaint B: Qutub Minar (~12 km south of Connaught Place)
    comp_b = api_client.post(
        "/api/v1/complaints",
        headers=_auth_header(citizen_tok),
        data={
            "title": "Dark streetlight pole near Qutub Minar",
            "description": "Three consecutive streetlamps have been out all week.",
            "category_id": categories["streetlights"]["id"],
            "latitude": "28.5245",
            "longitude": "77.1855",
            "address_landmark": "Mehrauli Road",
        },
    ).json()

    # 1. Keyword search
    kw_res = api_client.get("/api/v1/public/complaints", params={"q": "Rajiv Chowk"})
    assert kw_res.status_code == 200
    kw_codes = {item["tracking_code"] for item in kw_res.json()["items"]}
    assert comp_a["tracking_code"] in kw_codes
    assert comp_b["tracking_code"] not in kw_codes

    # 2. Category slug filter
    cat_res = api_client.get("/api/v1/public/complaints", params={"category_slug": "streetlights"})
    assert cat_res.status_code == 200
    cat_codes = {item["tracking_code"] for item in cat_res.json()["items"]}
    assert comp_b["tracking_code"] in cat_codes
    assert comp_a["tracking_code"] not in cat_codes

    # 3. Status filter
    status_res = api_client.get("/api/v1/public/complaints", params={"status": "SUBMITTED"})
    assert status_res.status_code == 200
    status_codes = {item["tracking_code"] for item in status_res.json()["items"]}
    assert {comp_a["tracking_code"], comp_b["tracking_code"]}.issubset(status_codes)

    # 4. PostGIS ST_DWithin radius filter (1.5 km around Rajiv Chowk excludes Qutub Minar)
    geo_res = api_client.get(
        "/api/v1/public/complaints",
        params={"lat": 28.6315, "lon": 77.2167, "radius_meters": 1500},
    )
    assert geo_res.status_code == 200, geo_res.text
    geo_codes = {item["tracking_code"] for item in geo_res.json()["items"]}
    assert comp_a["tracking_code"] in geo_codes
    assert comp_b["tracking_code"] not in geo_codes

    # 5. Missing lon paired with lat -> 422
    bad_geo = api_client.get("/api/v1/public/complaints", params={"lat": 28.6315})
    assert bad_geo.status_code == 422

    # 6. Public departments endpoint
    depts_res = api_client.get("/api/v1/public/departments")
    assert depts_res.status_code == 200
    dept_codes = {d["code"] for d in depts_res.json()}
    assert {"SANITATION", "ROADS", "ELECTRICAL"}.issubset(dept_codes)
