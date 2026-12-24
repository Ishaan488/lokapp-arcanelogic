# 01 — Architecture & Database Design (v0.1 Foundation)

This guide explains **how LOK App is organized** and **how the database stores everything** in plain, simple words.

---

## 1. Big-Picture Architecture

Instead of mixing database logic inside a web framework, LOK App keeps a **strict boundary** between the Backend API and the user interfaces:

```mermaid
flowchart LR
    CitizenWeb["Citizen & Public Web App (React)"] --> API["FastAPI Backend (REST API)"]
    StaffWeb["Staff & Supervisor Portal (React)"] --> API
    AndroidApp["Citizen Android App (Expo - v0.5)"] --> API
    API --> DB[("PostgreSQL + PostGIS (Neon / Supabase)")]
    API --> Storage["Photo Storage Adapter (Local Disk or Cloudinary)"]
```

### Why this matters
1. **One source of truth:** All rules (who can log in, who can change a complaint's status, and what personal details must stay hidden from the public) live in one place: `backend/`.
2. **Zero duplicate work for Android (`v0.5`):** Because the React web app talks to FastAPI using standard JSON and `Bearer` tokens, the Android app later talks to the **exact same endpoints** without changing backend logic.

---

## 2. How Locations Work (Why PostGIS?)

Every complaint has a real-world map pin (`latitude` and `longitude`).

If we only stored latitude and longitude as plain numbers, answering questions like *"Find all pothole complaints within 500 meters of this street"* or *"Check if someone already reported garbage within 40 meters"* would be slow and complicated.

With **PostGIS** (`GEOGRAPHY(Point, 4326)`):
- PostgreSQL natively understands Earth coordinates in **meters**.
- It builds a **spatial index** so distance searches and future hotspot maps (`v0.3` and `v0.4`) stay fast even with thousands of complaints.
- For convenience, the `complaints` table also saves `latitude` and `longitude` as plain numbers right next to the PostGIS `location` point so API responses can return `{ latitude, longitude }` instantly.

---

## 3. Database Tables Explained in Plain Words

> **Visual Diagram File:** Open **[01-schema-v0.1.dbml](./01-schema-v0.1.dbml)** in [dbdiagram.io/d](https://dbdiagram.io/d) or a VS Code DBML Viewer extension to explore an interactive visual diagram of every table, column note, enum, and foreign key.

In **v0.1**, the database has **7 focused tables** plus **1 counter sequence**:

```mermaid
erDiagram
    DEPARTMENTS ||--o{ USERS : "employs staff/supervisors"
    DEPARTMENTS ||--o{ CATEGORIES : "handles default category"
    DEPARTMENTS ||--o{ COMPLAINTS : "receives routed complaints"
    USERS ||--o{ COMPLAINTS : "reports (citizen) or works on (staff)"
    CATEGORIES ||--o{ COMPLAINTS : "classifies"
    COMPLAINTS ||--o{ COMPLAINT_MEDIA : "has issue & repair photos"
    COMPLAINTS ||--o{ COMPLAINT_ASSIGNMENTS : "tracks who assigned whom"
    COMPLAINTS ||--o{ COMPLAINT_EVENTS : "records full timeline"
```

### Table 1: `departments`
Stores the municipal teams that fix issues.
- **Initial seeded departments:**
  - `SANITATION` — Sanitation & Solid Waste Department
  - `ROADS` — Roads & Public Works Department
  - `ELECTRICAL` — Streetlighting & Electrical Department

### Table 2: `categories`
Stores the types of civic problems citizens can pick when submitting a report.
- Each category points to a `default_department_id` so the moment a citizen reports a **Pothole**, the system knows to send it to **Roads & Public Works** (`FR-03.5`).
- **Initial seeded categories:** `Garbage & Waste`, `Potholes & Damaged Roads`, `Streetlights`.

### Table 3: `users`
Stores every registered person using the platform, differentiated by their `role`:
- `CITIZEN` — Reports problems and tracks or reopens their own complaints.
- `MUNICIPAL_STAFF` — Field/department worker who works on assigned complaints and uploads repair proof. Belongs to a `department_id`.
- `DEPARTMENT_SUPERVISOR` — Oversees a department's queue and assigns/reassigns complaints to staff. Belongs to a `department_id`.
- `MUNICIPAL_ADMIN` — Manages departments, categories, staff accounts, and rules (`v0.2`).
- `HIGHER_OFFICIAL` — Views city-wide analytics and performance (`v0.4`).

> **Note on Public Users:** Someone browsing public complaints does **not** need an account in `users`. They read sanitized public endpoints that hide citizen identity.

### Table 4: `complaints`
The central record for a reported civic issue. Key columns:
- `tracking_code` — A human-friendly unique ID like `LOK-2026-00001` generated using a PostgreSQL sequence (`complaint_tracking_seq`) so two complaints never get the same number.
- `citizen_id` — Who submitted it *(hidden from all public API responses)*.
- `category_id` & `department_id` — What kind of problem it is and which department owns it.
- `assigned_staff_id` — The current staff member responsible for fixing it (if assigned).
- `status` — Current lifecycle stage (explained in Section 4 below).
- `location`, `latitude`, `longitude`, `address_landmark` — Exact map pin + optional human-readable landmark (e.g., *"Near Gate 2, Sector 4 Market"*).
- `rejection_reason` — Required whenever a complaint is rejected (`BR-09`).
- `resolution_notes` & `resolved_at` — Filled when staff completes the repair (`FR-06`).

### Table 5: `complaint_media`
Stores photos attached to a complaint.
- `media_kind` tells us **why** the photo was uploaded:
  - `REPORT_EVIDENCE` — Photo uploaded by the citizen showing the problem.
  - `RESOLUTION_EVIDENCE` — Photo uploaded by municipal staff proving the repair was completed.
- `storage_provider` (`local` or `cloudinary`), `storage_key`, and `file_url` let us switch seamlessly between local disk storage and Cloudinary.

### Table 6: `complaint_assignments` *(Append-Only History)*
Whenever a supervisor assigns a complaint to a staff member—or reassigns it to someone else—we **never overwrite** old history. Instead, we insert a new row recording:
- Which complaint (`complaint_id`)
- Who was given the task (`assigned_to_id`)
- Which supervisor assigned it (`assigned_by_id`)
- Optional note and exact timestamp (`created_at`)

### Table 7: `complaint_events` *(Append-Only Audit & Timeline)*
Every single time anything meaningful happens to a complaint (submitted, routed, status changed, assigned, resolved, rejected, or reopened), we insert a permanent row here in the **same database transaction**.
- This gives citizens and the public a clear step-by-step progress timeline (`FR-05.5`).
- It satisfies audit trail rules (`NFR-07`) because old events are never deleted or silently altered.

---

## 4. The 7-Stage Complaint Lifecycle (`FR-05.2`)

A complaint cannot jump randomly between statuses. Our backend enforces valid transitions:

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED : Citizen submits report
    SUBMITTED --> UNDER_REVIEW : Staff/Supervisor begins review
    SUBMITTED --> ASSIGNED : Supervisor assigns staff directly
    SUBMITTED --> REJECTED : Invalid/spam (requires reason)
    UNDER_REVIEW --> ASSIGNED : Supervisor assigns staff
    UNDER_REVIEW --> IN_PROGRESS : Authorized staff starts work
    UNDER_REVIEW --> REJECTED : Out of scope/invalid (requires reason)
    ASSIGNED --> IN_PROGRESS : Assigned staff starts field work
    ASSIGNED --> REJECTED : Verified invalid on inspection (requires reason)
    IN_PROGRESS --> RESOLVED : Staff uploads resolution notes & proof
    RESOLVED --> REOPENED : Citizen reports issue still not fixed
    REOPENED --> UNDER_REVIEW : Department reviews reopened case
    REOPENED --> ASSIGNED : Supervisor reassigns staff
    REOPENED --> IN_PROGRESS : Staff resumes work
```

---

## 5. How Privacy Protection Works (`FR-08.8`, `BR-07`)

We never return raw database rows from an API endpoint. Instead, FastAPI converts database objects through separate Pydantic schemas:
- **`PublicComplaintOut`:** Includes `tracking_code`, `title`, `description`, `category`, `department`, `status`, coordinates/landmark, issue/resolution photos, and public timeline events. **Completely omits** `citizen_id`, citizen name, email, and phone number.
- **`CitizenComplaintOut` / `StaffComplaintOut`:** Includes authorized details appropriate to that user's role.

---

## 6. How to Connect Your Cloud Database (Neon or Supabase)

1. Create a free PostgreSQL project on **Neon** or **Supabase**.
2. Copy `backend/.env.example` to `backend/.env` and paste your connection string into `DATABASE_URL`:
   - Example format: `postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require`
   - *(Tip for Supabase: pick the **Session Pooler** or **Direct** connection URI, not Transaction Pooler port `6543`, so Alembic migrations run smoothly.)*
3. Run Alembic migrations inside `backend/`:
   - This automatically executes `CREATE EXTENSION IF NOT EXISTS postgis;` and builds all 7 tables + indexes.
4. Run `python -m scripts.seed`:
   - Safely inserts initial departments, categories (`Garbage`, `Potholes`, `Streetlights`), and ready-to-test user accounts for every role.
