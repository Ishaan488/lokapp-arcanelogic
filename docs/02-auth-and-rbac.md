# 02 — Authentication & Role-Based Access Control (`FR-01`)

This guide explains **how login, registration, tokens, and user permissions work** in LOK App in simple words.

---

## 1. How Authentication Works (Why Two Tokens?)

When a user registers or logs in, the backend returns **two signed JWT tokens**:

1. **`access_token`** *(short-lived, default 60 minutes)*
   - Sent by the web or mobile app on protected API calls inside the HTTP header:
     `Authorization: Bearer <access_token>`
2. **`refresh_token`** *(longer-lived, default 14 days)*
   - Stored safely on the device (`localStorage` on Web, `SecureStore` on Expo Android in `v0.5`).
   - Used **only** on `POST /api/v1/auth/refresh` to get a fresh `access_token` when the old one expires—so users don't get logged out in the middle of filing a complaint.

### Built-in Security Protections (`FR-01.3`, `FR-01.6`, `NFR-03`)
- **Passwords are never stored as plain text:** Every password is salted and hashed with `bcrypt` (`app/core/security.py`).
- **No self-promotion to Admin/Staff:** `POST /api/v1/auth/register` **always** creates a `CITIZEN` account, ignoring any `role` field an attacker might try to inject.
- **Strict token-type checks:** A `refresh_token` cannot be used as a `Bearer` token to call normal APIs, and an `access_token` cannot be passed to `/auth/refresh`.
- **Instant deactivation enforcement:** Every authenticated request loads the user from PostgreSQL and verifies `is_active == True`. If an admin disables an account, its tokens stop working immediately.

---

## 2. The 5 User Roles & What They Can Do

| Role | Who they are | Department-bound? | Key permissions |
|---|---|---|---|
| `CITIZEN` | Everyday resident | No | Submit complaints, view/reopen own complaints, browse public feed |
| `MUNICIPAL_STAFF` | Field/department worker | Yes (`department_id`) | View assigned/department work, move complaints to `IN_PROGRESS` or `RESOLVED` with proof |
| `DEPARTMENT_SUPERVISOR` | Head of a municipal department | Yes (`department_id`) | Review department queue, assign/reassign complaints to staff in their department, reject invalid reports |
| `MUNICIPAL_ADMIN` | Platform administrator | No | Manage departments, categories, staff accounts, and SLA rules (`v0.2`) |
| `HIGHER_OFFICIAL` | Senior municipal leadership | No | Access city-wide dashboards, SLA trends, and hotspot analytics (`v0.4`) |

*(Unauthenticated public visitors do not log in—they only access public, PII-stripped endpoints.)*

### How endpoints enforce roles in code
In `backend/app/api/deps.py`, any route can require specific roles in one readable line:

```python
current_user: Annotated[
    User,
    Depends(require_roles(UserRole.DEPARTMENT_SUPERVISOR, UserRole.MUNICIPAL_ADMIN)),
]
```
If a `CITIZEN` calls that route, FastAPI immediately stops the request with **HTTP `403 Forbidden`**.

---

## 3. Endpoints Built in Section 2

| Method | Endpoint | Access | What it does |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Public | Registers a new `CITIZEN` account and returns `access_token` + `refresh_token` |
| `POST` | `/api/v1/auth/login` | Public | Logs in any active user (`CITIZEN` or municipal role) and returns tokens |
| `POST` | `/api/v1/auth/refresh` | Public (with refresh token) | Exchanges a valid `refresh_token` for a fresh token pair |
| `POST` | `/api/v1/auth/logout` | Any logged-in user | Confirms active session logout before client clears stored tokens |
| `GET` | `/api/v1/users/me` | Any logged-in user | Returns the caller's own profile (including department info if staff/supervisor) |
| `PATCH` | `/api/v1/users/me` | Any logged-in user | Updates `full_name` and/or `phone` (`FR-01.4`) |
| `POST` | `/api/v1/users/me/password` | Any logged-in user | Verifies `current_password` and updates `new_password` |
| `GET` | `/api/v1/users/department-staff` | `DEPARTMENT_SUPERVISOR`, `MUNICIPAL_ADMIN` | Lists active `MUNICIPAL_STAFF` (restricted to the supervisor's own department) |

---

## 4. Seeded Test Accounts (For Local Testing & Demos)

All seeded accounts share the development password: **`Password@123`**

| Email | Role | Department |
|---|---|---|
| `citizen@lokapp.in` | `CITIZEN` | — |
| `sanitation.supervisor@lokapp.in` | `DEPARTMENT_SUPERVISOR` | `SANITATION` |
| `sanitation.staff@lokapp.in` | `MUNICIPAL_STAFF` | `SANITATION` |
| `roads.supervisor@lokapp.in` | `DEPARTMENT_SUPERVISOR` | `ROADS` |
| `roads.staff@lokapp.in` | `MUNICIPAL_STAFF` | `ROADS` |
| `electrical.supervisor@lokapp.in` | `DEPARTMENT_SUPERVISOR` | `ELECTRICAL` |
| `electrical.staff@lokapp.in` | `MUNICIPAL_STAFF` | `ELECTRICAL` |
| `admin@lokapp.in` | `MUNICIPAL_ADMIN` | — |
| `official@lokapp.in` | `HIGHER_OFFICIAL` | — |

### How to try it interactively right now
From inside `backend/`:
```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```
Then open **`http://localhost:8000/docs`** in your browser to test login and `Authorize` with the returned `access_token`.
