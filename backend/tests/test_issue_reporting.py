"""End-to-end automated tests for FR-02, FR-03.5, and NFR-05:
- Active categories endpoint
- Complaint submission with photo upload validation (magic bytes)
- Collision-free tracking ID (`LOK-YYYY-NNNNN`)
- PostGIS `POINT(longitude latitude)` storage axis order check
- Deterministic routing to category's mapped department
- Owner-scoped `My Complaints` listing and detail retrieval
"""

import re
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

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


def test_list_active_categories(api_client: TestClient) -> None:
    res = api_client.get("/api/v1/categories")
    assert res.status_code == 200, res.text
    categories = res.json()

    slugs = {c["slug"]: c["default_department"]["code"] for c in categories}
    assert slugs["garbage"] == "SANITATION"
    assert slugs["potholes"] == "ROADS"
    assert slugs["streetlights"] == "ELECTRICAL"


def test_submit_complaint_with_photo_routing_postgis_and_owner_scoping(
    api_client: TestClient,
    db_session: Session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "STORAGE_PROVIDER", "local")
    monkeypatch.setattr(settings, "LOCAL_UPLOADS_DIR", str(tmp_path))

    categories = {c["slug"]: c for c in api_client.get("/api/v1/categories").json()}
    potholes_id = categories["potholes"]["id"]

    citizen_tok = _login(api_client, "citizen@lokapp.in")

    # 1. Submit valid pothole complaint with PNG evidence photo
    create_res = api_client.post(
        "/api/v1/complaints",
        headers=_auth_header(citizen_tok),
        data={
            "title": "Deep pothole near Connaught Place",
            "description": "Large pothole on the outer circle lane causing traffic slowdown.",
            "category_id": potholes_id,
            "latitude": "28.6139",
            "longitude": "77.2090",
            "address_landmark": "Near Connaught Place",
        },
        files={"photo": ("road_damage.png", VALID_PNG_BYTES, "image/png")},
    )
    assert create_res.status_code == 201, create_res.text
    created = create_res.json()

    assert re.match(r"^LOK-\d{4}-\d{5}$", created["tracking_code"])
    assert created["status"] == "SUBMITTED"
    assert created["department"]["code"] == "ROADS"
    assert created["category"]["slug"] == "potholes"
    assert created["address_landmark"] == "Near Connaught Place"

    assert len(created["media_items"]) == 1
    media = created["media_items"][0]
    assert media["media_kind"] == "REPORT_EVIDENCE"
    assert media["mime_type"] == "image/png"
    assert media["file_size_bytes"] == len(VALID_PNG_BYTES)
    assert "uploaded_by_id" not in media
    assert "storage_key" not in media

    # Verify photo actually written inside isolated tmp_path
    stored_files = list((tmp_path / "reports").glob("*.png"))
    assert len(stored_files) == 1

    # Verify initial immutable timeline events
    event_types = [ev["event_type"] for ev in created["events"]]
    assert event_types == ["COMPLAINT_SUBMITTED", "DEPARTMENT_ROUTED"]
    assert all("actor_id" not in ev for ev in created["events"])

    # Verify PostGIS POINT(longitude latitude) axis order directly in PostgreSQL
    complaint_id = uuid.UUID(created["id"])
    row = db_session.execute(
        text(
            "SELECT ST_X(location::geometry) AS lon, ST_Y(location::geometry) AS lat "
            "FROM complaints WHERE id = :id"
        ),
        {"id": complaint_id},
    ).one()
    assert row.lon == pytest.approx(77.2090)
    assert row.lat == pytest.approx(28.6139)

    # 2. Owner can view complaint via /mine and /mine/{tracking_code} and /mine/{id}
    mine_list = api_client.get("/api/v1/complaints/mine", headers=_auth_header(citizen_tok))
    assert mine_list.status_code == 200
    assert any(c["tracking_code"] == created["tracking_code"] for c in mine_list.json())

    by_code = api_client.get(
        f"/api/v1/complaints/mine/{created['tracking_code'].lower()}",
        headers=_auth_header(citizen_tok),
    )
    assert by_code.status_code == 200
    assert by_code.json()["id"] == created["id"]

    by_id = api_client.get(
        f"/api/v1/complaints/mine/{created['id']}",
        headers=_auth_header(citizen_tok),
    )
    assert by_id.status_code == 200
    assert by_id.json()["tracking_code"] == created["tracking_code"]

    # 3. A different registered citizen gets 404 when requesting Citizen A's complaint via /mine
    other_tok = api_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Second Citizen",
            "email": "second.citizen@example.com",
            "password": "StrongPassword@123",
        },
    ).json()["access_token"]
    other_attempt = api_client.get(
        f"/api/v1/complaints/mine/{created['tracking_code']}",
        headers=_auth_header(other_tok),
    )
    assert other_attempt.status_code == 404


def test_complaint_validation_and_role_restrictions(
    api_client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "STORAGE_PROVIDER", "local")
    monkeypatch.setattr(settings, "LOCAL_UPLOADS_DIR", str(tmp_path))

    categories = {c["slug"]: c for c in api_client.get("/api/v1/categories").json()}
    garbage_id = categories["garbage"]["id"]

    citizen_tok = _login(api_client, "citizen@lokapp.in")
    staff_tok = _login(api_client, "sanitation.staff@lokapp.in")

    # 1. Fake image disguised as .jpg -> 400
    fake_img = api_client.post(
        "/api/v1/complaints",
        headers=_auth_header(citizen_tok),
        data={
            "title": "Garbage overflow near gate",
            "description": "Overflowing garbage bin has not been cleared for three days.",
            "category_id": garbage_id,
            "latitude": "28.6139",
            "longitude": "77.2090",
        },
        files={"photo": ("photo.jpg", b"<html>malicious</html>", "image/jpeg")},
    )
    assert fake_img.status_code == 400
    assert not (tmp_path / "reports").exists()

    # 2. Out-of-range latitude -> 422
    bad_lat = api_client.post(
        "/api/v1/complaints",
        headers=_auth_header(citizen_tok),
        data={
            "title": "Garbage overflow near gate",
            "description": "Overflowing garbage bin has not been cleared for three days.",
            "category_id": garbage_id,
            "latitude": "95.0",
            "longitude": "77.2090",
        },
    )
    assert bad_lat.status_code == 422

    # 3. Too-short title -> 422
    short_title = api_client.post(
        "/api/v1/complaints",
        headers=_auth_header(citizen_tok),
        data={
            "title": "abc",
            "description": "Overflowing garbage bin has not been cleared for three days.",
            "category_id": garbage_id,
            "latitude": "28.6139",
            "longitude": "77.2090",
        },
    )
    assert short_title.status_code == 422

    # 4. Municipal staff calling POST /api/v1/complaints -> 403
    staff_attempt = api_client.post(
        "/api/v1/complaints",
        headers=_auth_header(staff_tok),
        data={
            "title": "Staff trying to submit report",
            "description": "Municipal staff accounts cannot submit citizen complaints.",
            "category_id": garbage_id,
            "latitude": "28.6139",
            "longitude": "77.2090",
        },
    )
    assert staff_attempt.status_code == 403
