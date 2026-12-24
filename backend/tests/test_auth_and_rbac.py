"""End-to-end automated tests for FR-01: User Registration, Authentication & RBAC."""

from fastapi.testclient import TestClient


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_citizen_registration_and_privilege_escalation_prevention(api_client: TestClient) -> None:
    # Even if an attacker sends `"role": "MUNICIPAL_ADMIN"`, self-registration must create a CITIZEN
    res = api_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "  Test Citizen  ",
            "email": "New.Citizen@Example.COM",
            "phone": " 9876543210 ",
            "password": "StrongPassword@123",
            "role": "MUNICIPAL_ADMIN",
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()

    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["user"]["email"] == "new.citizen@example.com"
    assert body["user"]["full_name"] == "Test Citizen"
    assert body["user"]["phone"] == "9876543210"
    assert body["user"]["role"] == "CITIZEN"
    assert body["user"]["department"] is None
    assert "password_hash" not in body["user"]

    # Duplicate registration must be rejected with 409 Conflict
    dup = api_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Duplicate User",
            "email": "new.citizen@example.com",
            "password": "StrongPassword@123",
        },
    )
    assert dup.status_code == 409


def test_login_refresh_profile_password_and_logout(api_client: TestClient) -> None:
    # Wrong password -> 401
    bad_login = api_client.post(
        "/api/v1/auth/login",
        json={"email": "citizen@lokapp.in", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid seeded citizen login -> 200
    login_res = api_client.post(
        "/api/v1/auth/login",
        json={"email": "CITIZEN@lokapp.in", "password": "Password@123"},
    )
    assert login_res.status_code == 200, login_res.text
    tokens = login_res.json()
    access_token = tokens["access_token"]
    refresh_token = tokens["refresh_token"]

    # Token type misuse checks:
    # 1. Refresh token cannot be used as Bearer access token
    misuse_refresh = api_client.get("/api/v1/users/me", headers=_auth_header(refresh_token))
    assert misuse_refresh.status_code == 401

    # 2. Access token cannot be passed to /auth/refresh
    misuse_access = api_client.post("/api/v1/auth/refresh", json={"refresh_token": access_token})
    assert misuse_access.status_code == 401

    # Valid refresh -> 200
    refreshed = api_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert refreshed.status_code == 200
    access_token = refreshed.json()["access_token"]

    # Fetch own profile (FR-01.4)
    me_res = api_client.get("/api/v1/users/me", headers=_auth_header(access_token))
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "citizen@lokapp.in"

    # Update profile name & phone (FR-01.4)
    patch_res = api_client.patch(
        "/api/v1/users/me",
        headers=_auth_header(access_token),
        json={"full_name": "Aarav Sharma Updated", "phone": "9111111111"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["full_name"] == "Aarav Sharma Updated"
    assert patch_res.json()["phone"] == "9111111111"

    # Change password & verify login works with new password (inside rolled-back savepoint)
    pw_res = api_client.post(
        "/api/v1/users/me/password",
        headers=_auth_header(access_token),
        json={"current_password": "Password@123", "new_password": "NewPassword@456"},
    )
    assert pw_res.status_code == 200

    relogin = api_client.post(
        "/api/v1/auth/login",
        json={"email": "citizen@lokapp.in", "password": "NewPassword@456"},
    )
    assert relogin.status_code == 200

    # Logout (FR-01.2)
    logout_res = api_client.post("/api/v1/auth/logout", headers=_auth_header(access_token))
    assert logout_res.status_code == 200


def test_rbac_enforcement_across_roles(api_client: TestClient) -> None:
    # Unauthenticated request -> 401
    unauth = api_client.get("/api/v1/users/department-staff")
    assert unauth.status_code == 401

    # 1. Citizen is forbidden (403) from accessing staff listing (FR-01.6)
    citizen_tok = api_client.post(
        "/api/v1/auth/login",
        json={"email": "citizen@lokapp.in", "password": "Password@123"},
    ).json()["access_token"]
    citizen_attempt = api_client.get(
        "/api/v1/users/department-staff",
        headers=_auth_header(citizen_tok),
    )
    assert citizen_attempt.status_code == 403

    # 2. Regular Municipal Staff is also forbidden (403) from supervisor/admin staff listing
    staff_tok = api_client.post(
        "/api/v1/auth/login",
        json={"email": "sanitation.staff@lokapp.in", "password": "Password@123"},
    ).json()["access_token"]
    staff_attempt = api_client.get(
        "/api/v1/users/department-staff",
        headers=_auth_header(staff_tok),
    )
    assert staff_attempt.status_code == 403

    # 3. Sanitation Supervisor gets 200 and ONLY sees SANITATION staff
    sup_tok = api_client.post(
        "/api/v1/auth/login",
        json={"email": "sanitation.supervisor@lokapp.in", "password": "Password@123"},
    ).json()["access_token"]
    sup_res = api_client.get(
        "/api/v1/users/department-staff",
        headers=_auth_header(sup_tok),
    )
    assert sup_res.status_code == 200
    sup_staff = sup_res.json()
    assert len(sup_staff) >= 1
    assert all(member["department"]["code"] == "SANITATION" for member in sup_staff)

    # 4. Municipal Admin gets 200 and sees staff across all 3 seeded departments
    admin_tok = api_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@lokapp.in", "password": "Password@123"},
    ).json()["access_token"]
    admin_res = api_client.get(
        "/api/v1/users/department-staff",
        headers=_auth_header(admin_tok),
    )
    assert admin_res.status_code == 200
    dept_codes = {member["department"]["code"] for member in admin_res.json()}
    assert {"SANITATION", "ROADS", "ELECTRICAL"}.issubset(dept_codes)
