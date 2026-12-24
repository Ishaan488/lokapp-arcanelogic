# LOK App — System Design & Architecture Diagrams (Living Document)

> **Current Architecture Version:** `v0.2` *(Core Operational Spine + Governance, SLAs, Notifications & Admin Console)*  
> **Last Updated:** `v0.2` Release  
> **Update Rule:** This file is updated at the end of every version (`v0.3`, `v0.4`, `v0.5`) so it always matches the real, running codebase.

LOK App uses a strict **client-agnostic REST API architecture** backed by **Neon PostgreSQL 16 + PostGIS 3.6**, pluggable **Storage & Email Adapters**, and an in-process **Async Background SLA Worker**. All authentication, role-based access control, workflow rules, privacy redaction, and SLA enforcement live inside `backend/`, so every client surface (Web now, Android in `v0.5`) shares one reliable source of truth.

---

## 1. Full System Architecture (`v0.2` Layered View)

```mermaid
flowchart TB
    subgraph CLIENT["1. Client Layer — React + TypeScript + Vite + Leaflet (web/)"]
        PUB_UI["Public Feed and Map (/, /complaints/:id)"]
        CIT_UI["Citizen Portal (/report, /my/complaints)"]
        OPS_UI["Staff and Supervisor Portal (/portal)"]
        ADM_UI["Municipal Admin Console (/admin)"]
        BELL_UI["In-App Notification Bell and SLA Badges"]
        API_CLIENT["Typed Fetch Client (lib/api.ts — JWT Bearer + Auto 401 Refresh)"]

        PUB_UI --> API_CLIENT
        CIT_UI --> API_CLIENT
        OPS_UI --> API_CLIENT
        ADM_UI --> API_CLIENT
        BELL_UI --> API_CLIENT
    end

    subgraph BOUNDARY["2. HTTP, Security and DTO Boundary (backend/app/api and schemas)"]
        MW["CORS Middleware and Local Static Mount (/uploads)"]
        RBAC["JWT Verification and Role Guards (deps.py: get_current_user, require_roles)"]
        DTO["Role-Scoped Pydantic v2 DTOs (Public PII-Stripped vs Citizen vs Staff vs Admin)"]
        R_PUB["Public Routes (/api/v1/public)"]
        R_AUTH["Auth and Profile Routes (/api/v1/auth, /users, /categories)"]
        R_CIT["Citizen Complaint Routes (/api/v1/complaints)"]
        R_OPS["Municipal Operations Routes (/api/v1/staff/complaints)"]
        R_SLA_NOTIF["Notifications and SLA Routes (/api/v1/notifications, /sla)"]
        R_ADM["Admin Governance Routes (/api/v1/admin)"]

        MW --> RBAC
        RBAC --> R_AUTH
        RBAC --> R_CIT
        RBAC --> R_OPS
        RBAC --> R_SLA_NOTIF
        RBAC --> R_ADM
        MW --> R_PUB
        R_PUB --> DTO
        R_CIT --> DTO
        R_OPS --> DTO
        R_ADM --> DTO
    end

    subgraph SERVICES["3. Business Services and Background Worker (backend/app/services and main.py)"]
        SVC_COMP["Complaint Submission and Deterministic Routing (complaints.py)"]
        SVC_LIFE["7-State Lifecycle, Assignment and Resolution Engine (lifecycle.py)"]
        SVC_PUB["Public Search, PostGIS Radius Filter and Coordinate Rounder (public_complaints.py)"]
        SVC_SLA["SLA Precedence Resolver and Auto-Escalation Engine (sla.py)"]
        BG_WORKER["Async Lifespan SLA Worker (main.py — scans active deadlines every 60s)"]
        SVC_NOTIF["Event-Driven Notification Service (notifications.py)"]
        SVC_ADM["Admin CRUD and Immutable Audit Service (admin.py)"]

        BG_WORKER --> SVC_SLA
        SVC_COMP --> SVC_SLA
        SVC_COMP --> SVC_NOTIF
        SVC_LIFE --> SVC_SLA
        SVC_LIFE --> SVC_NOTIF
        SVC_SLA --> SVC_NOTIF
    end

    subgraph ADAPTERS["4. Pluggable Infrastructure Adapters (.env Driven)"]
        ADP_STORE["Storage Adapter (storage.py — Magic-Byte Image Check)"]
        LOCAL_DISK["Local Disk (backend/uploads/)"]
        CLOUDINARY["Cloudinary Object Storage"]
        ADP_MAIL["Email Adapter (email_sender.py — Post-Commit Dispatch)"]
        CONSOLE_MAIL["Console Logger (Dev/Test)"]
        SMTP_MAIL["SMTP / STARTTLS Server"]

        ADP_STORE --> LOCAL_DISK
        ADP_STORE --> CLOUDINARY
        ADP_MAIL --> CONSOLE_MAIL
        ADP_MAIL --> SMTP_MAIL
    end

    subgraph DB["5. Persistence and Spatial Engine (Neon PostgreSQL 16 + PostGIS 3.6)"]
        DB_MASTER["Master Config Tables (departments, categories, users, sla_rules)"]
        DB_CORE["Operational Tables (complaints with PostGIS POINT + GiST index, complaint_media)"]
        DB_AUDIT["Append-Only History Tables (complaint_assignments, complaint_events, complaint_escalations, notifications, admin_audit_logs)"]
    end

    API_CLIENT -->|"HTTPS / JSON / Multipart"| MW
    R_PUB --> SVC_PUB
    R_CIT --> SVC_COMP
    R_CIT --> SVC_LIFE
    R_OPS --> SVC_LIFE
    R_SLA_NOTIF --> SVC_NOTIF
    R_SLA_NOTIF --> SVC_SLA
    R_ADM --> SVC_ADM

    SVC_COMP --> ADP_STORE
    SVC_LIFE --> ADP_STORE
    SVC_NOTIF --> ADP_MAIL

    SVC_COMP --> DB_MASTER
    SVC_COMP --> DB_CORE
    SVC_COMP --> DB_AUDIT
    SVC_LIFE --> DB_CORE
    SVC_LIFE --> DB_AUDIT
    SVC_PUB --> DB_CORE
    SVC_PUB --> DB_AUDIT
    SVC_SLA --> DB_MASTER
    SVC_SLA --> DB_CORE
    SVC_SLA --> DB_AUDIT
    SVC_NOTIF --> DB_AUDIT
    SVC_ADM --> DB_MASTER
    SVC_ADM --> DB_AUDIT
```

---

## 2. End-to-End Operational & SLA Runtime Sequence

This diagram traces the real execution path from a citizen submitting a report through automatic SLA monitoring, supervisor assignment, field resolution, and citizen review/reopen.

```mermaid
sequenceDiagram
    actor Citizen
    participant Web as React Web App (web/)
    participant API as FastAPI + Services
    participant Store as Storage Adapter
    participant DB as Neon PostgreSQL + PostGIS
    participant Mail as Email Adapter
    participant Worker as Async SLA Worker
    actor Supervisor
    actor Staff

    Citizen->>Web: Fill report form, pin map location, attach photo
    Web->>API: POST /api/v1/complaints (multipart FormData + Bearer JWT)
    API->>Store: Validate magic bytes and size, save photo
    alt DB transaction fails
        API->>Store: Delete orphan photo (rollback cleanup)
    else Valid photo stored
        API->>DB: Single TX: next tracking code, POINT(lon lat), route dept, stamp SLA deadlines, insert media, events, notification
        DB-->>API: Transaction committed
        API->>Mail: Post-commit email dispatch (COMPLAINT_SUBMITTED)
        API-->>Web: 201 Created (CitizenComplaintDetailOut with LOK-YYYY-NNNNN + SLA)
    end

    loop Every SLA_WORKER_INTERVAL_SECONDS (or POST /api/v1/sla/evaluate)
        Worker->>DB: Scan active complaints with resolution_due_at
        alt 75% elapsed (first time only)
            Worker->>DB: Flag sla_approaching_notified_at and insert SLA_APPROACHING notification
            Worker->>Mail: Send SLA warning email to Supervisor and assigned Staff
        else Past resolution_due_at (Level 0 to 1)
            Worker->>DB: Record escalation L1, SLA_ESCALATED event, SLA_BREACHED notifications
            Worker->>Mail: Notify Department Supervisor and Citizen
        else Past due + L2 window (Level 1 to 2)
            Worker->>DB: Record escalation L2, SLA_ESCALATED event, SLA_BREACHED notifications
            Worker->>Mail: Notify Higher Officials and Municipal Admins
        end
    end

    Supervisor->>API: POST /api/v1/staff/complaints/:code/assign
    API->>DB: Set assigned_staff, first_responded_at, append assignment, event, notifications
    API->>Mail: Email assigned Staff and Citizen

    Staff->>API: POST /api/v1/staff/complaints/:code/status (IN_PROGRESS)
    Staff->>API: POST /api/v1/staff/complaints/:code/resolve (notes + proof photo)
    API->>Store: Validate and store resolution proof photo
    API->>DB: Mark RESOLVED, stamp resolved_at, append event and COMPLAINT_RESOLVED notification
    API->>Mail: Email Citizen

    Citizen->>Web: Review resolution proof and timeline
    opt Issue still not fixed
        Citizen->>API: POST /api/v1/complaints/mine/:code/reopen (reason)
        API->>DB: Set REOPENED, clear resolved_at, stamp fresh SLA window, preserve old history
        API->>Mail: Notify Supervisor and Staff
    end
```

---

## 3. Multi-Lens Privacy & DTO Redaction Architecture

LOK App never returns raw SQLAlchemy ORM rows from API endpoints. One complaint record in PostgreSQL is projected through **three separate Pydantic v2 lenses** depending on the caller:

```mermaid
flowchart LR
    RAW[("Single Row in complaints + Joined Tables (Exact GPS, Citizen PII, Staff IDs, Audit Log)")]

    RAW --> PUB_LENS["Public Lens (PublicComplaintDetailOut)"]
    RAW --> CIT_LENS["Citizen Owner Lens (CitizenComplaintDetailOut)"]
    RAW --> OPS_LENS["Municipal Staff/Supervisor Lens (StaffComplaintDetailOut)"]

    PUB_LENS --> PUB_OUT["Approximate Pin (3 decimal rounding, ~110m) + Photos + Public Timeline + SLA Status (Zero PII; exact PostGIS ST_DWithin runs server-side only)"]
    CIT_LENS --> CIT_OUT["Owner-Scoped Only (citizen_id == user.id): Exact Pin + Photos + SLA + Escalations + Public Timeline + Reopen Action"]
    OPS_LENS --> OPS_OUT["Department-Scoped Only (403 across depts): Reporter Contact Card + Exact Pin + Assignment History + Escalation History + Actor-Attributed Audit Timeline"]
```

---

## 4. SLA Rule Precedence & Escalation Decision Flow

```mermaid
flowchart TD
    START["Complaint Submitted or Reopened"] --> R1{"Active Category-Specific SLA Rule exists?"}
    R1 -->|"Yes"| USE_CAT["Use Category Rule (e.g. Garbage: 4h / 24h)"]
    R1 -->|"No"| R2{"Active Department-Wide SLA Rule exists?"}
    R2 -->|"Yes"| USE_DEPT["Use Department Rule"]
    R2 -->|"No"| USE_GLOBAL["Use Global Fallback Rule (General: 12h / 48h)"]

    USE_CAT --> STAMP["Stamp response_due_at and resolution_due_at on complaint"]
    USE_DEPT --> STAMP
    USE_GLOBAL --> STAMP

    STAMP --> CHECK{"SLA Worker Evaluates Active Complaint"}
    CHECK -->|"Elapsed < approaching %"| ONTRACK["ON_TRACK (No alert)"]
    CHECK -->|"Elapsed >= approaching % and not yet warned"| WARN["APPROACHING_DEADLINE (One-time SLA_APPROACHING alert)"]
    CHECK -->|"Current time > resolution_due_at and level == 0"| L1["OVERDUE — Level 1 Escalation (Supervisor + Citizen notified, SLA_ESCALATED logged)"]
    CHECK -->|"Overdue >= L2 window and level == 1"| L2["OVERDUE — Level 2 Escalation (Higher Officials + Admins notified, SLA_ESCALATED logged)"]
```

---

## 5. Codebase-to-Architecture Component Map

| Architectural Component | File Path(s) | Plain-English Responsibility |
|---|---|---|
| Config & Env Loader | `backend/app/core/config.py` | Reads `DATABASE_URL` (auto-normalizing Neon/Supabase URIs), JWT secrets, storage, email, and SLA worker settings |
| Security Helpers | `backend/app/core/security.py` | `bcrypt` password hashing and signed JWT `access` / `refresh` token creation & decoding |
| Auth & RBAC Guards | `backend/app/api/deps.py` | Verifies Bearer `access` tokens, checks `is_active`, and enforces 5-role access (`require_roles`) |
| ORM Tables (12 total) | `backend/app/models/*.py` | SQLAlchemy 2.0 + GeoAlchemy2 PostGIS models matching Alembic migrations `0001` & `0002` |
| Pydantic v2 DTOs | `backend/app/schemas/*.py` | Enforces strict input validation and separate Public, Citizen, Staff, and Admin output shapes |
| Complaint Submission & Routing | `backend/app/services/complaints.py` | Generates `LOK-YYYY-NNNNN` IDs, stores PostGIS `POINT(lon lat)`, routes by category, stamps SLA, logs events |
| Lifecycle & Assignment Engine | `backend/app/services/lifecycle.py` | Enforces 7-state workflow, department isolation, append-only assignments, rejection reasons, resolution proof, and reopen |
| Public Search & Redaction | `backend/app/services/public_complaints.py` | Runs keyword, category, status, and PostGIS `ST_DWithin` radius queries while rounding public coordinates |
| SLA & Escalation Engine | `backend/app/services/sla.py` | Resolves SLA rule precedence, computes live SLA states, and performs idempotent warnings + Level 1/2 escalations |
| Background SLA Worker | `backend/app/main.py` | FastAPI async `lifespan` task running `run_sla_evaluation_cycle` periodically (disabled in `APP_ENV=test`) |
| Notification Service | `backend/app/services/notifications.py` | Queues in-app notification rows in the main DB transaction and sends emails safely post-commit |
| Admin & Audit Service | `backend/app/services/admin.py` | Manages departments, category routing, staff accounts/roles, SLA rules, and appends to `admin_audit_logs` |
| Storage Adapter | `backend/app/services/storage.py` | Magic-byte image check + size cap with swappable `LocalStorageAdapter` and `CloudinaryStorageAdapter` |
| Email Adapter | `backend/app/services/email_sender.py` | Swappable `ConsoleEmailAdapter` (dev/tests) and `SmtpEmailAdapter` (live SMTP/TLS) |
| API Router Layer | `backend/app/api/router.py` & `routes/*.py` | Mounts all 8 FastAPI route modules under `/api/v1` |
| Typed Web API Client | `web/src/lib/api.ts` & `web/src/types/api.ts` | Attaches JWT Bearer tokens, auto-refreshes once on `401`, and keeps DTO types aligned with FastAPI |
| Web UI Portals | `web/src/pages/*.tsx` & `web/src/components/*.tsx` | Public Feed/Map, Citizen Portal, Staff/Supervisor Portal, 5-tab Admin Console, Notification Bell & SLA badges |

---

## 6. Architecture Evolution Log

| Version | Status | What Was Added to the System Architecture |
|---|---|---|
| **`v0.1`** | Completed | Client-agnostic FastAPI REST API, Neon PostgreSQL + PostGIS (`7` app tables + GiST index), 5-role JWT Bearer RBAC, Local/Cloudinary Storage Adapter, 7-state lifecycle engine, PII-stripped public search, React + TypeScript + Vite + Leaflet SPA |
| **`v0.2`** | **Current** | `4` new tables (`sla_rules`, `complaint_escalations`, `notifications`, `admin_audit_logs`), async lifespan SLA worker, Level 1/Level 2 auto-escalations, pluggable Console/SMTP Email Adapter, Notification Bell, SLA badges, and 5-tab `/admin` Console |

### Planned Plug-In Points (Not Built Yet)
- **`v0.3` — Intelligence Layer (`FR-10`, `FR-03`):** Plugs a duplicate-detection service (`PostGIS ST_DWithin` + text similarity) and an assistive AI classification/routing adapter into the submission & supervisor review workflow, keeping manual override as the source of truth.
- **`v0.4` — Strategic Layer (`FR-11`):** Adds read-only SQL/PostGIS aggregation endpoints and a Higher Official Analytics Dashboard consuming the existing operational, SLA, and spatial tables.
- **`v0.5` — Citizen Android App (`NFR-02`):** Adds a React Native (Expo) mobile client reusing the TypeScript API contracts in `web/src/types/api.ts` and calling the exact same FastAPI endpoints.
