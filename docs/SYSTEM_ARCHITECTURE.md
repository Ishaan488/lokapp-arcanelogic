# LOK App — System Design & High-Level Architecture

> **Current System Version:** `v0.2` *(Operational Platform + SLA Governance, Notifications & Admin Control)*  
> **Living Document:** Updated at each release (`v0.3` → `v0.5`) to reflect the high-level technical architecture of the system.

---

## 1. High-Level System Architecture (`v0.2`)

LOK App follows a **decoupled, stateless REST architecture** backed by a unified **relational + geospatial database (PostgreSQL + PostGIS)**, an **in-process background scheduler**, and **pluggable infrastructure adapters** for media storage and email delivery.

```mermaid
flowchart TB
    subgraph CLIENTS["Client Tier"]
        PUBLIC_WEB["Public Web Portal (Map, Search, Status Timeline)"]
        CITIZEN_WEB["Citizen Web App (Issue Reporting, Tracking, Reopen)"]
        OPS_WEB["Municipal Operations Portal (Department Queue, Assignment, Resolution)"]
        ADMIN_WEB["Admin Console (Departments, Routing Rules, Staff, SLA Policies)"]
    end

    subgraph EDGE["API Gateway & Security Tier (FastAPI)"]
        GATEWAY["REST API Gateway (HTTPS / JSON & Multipart)"]
        AUTH_RBAC["JWT Authentication & 5-Role RBAC Guard"]
        REDACTION["Response Projection & Privacy Redaction Layer"]
    end

    subgraph CORE["Application & Domain Tier"]
        INGEST["Complaint Ingestion & Deterministic Routing Engine"]
        WORKFLOW["7-State Workflow & Assignment State Machine"]
        GEO_SEARCH["Public Search & Geospatial Query Service"]
        SLA_ENGINE["SLA Policy & Multi-Level Escalation Engine"]
        SCHEDULER["Background SLA Scheduler (Periodic Async Worker)"]
        NOTIF_HUB["Event-Driven Notification Dispatcher"]
        ADMIN_GOV["Administrative Configuration & Audit Service"]
    end

    subgraph INFRA["External Services & Storage Tier"]
        DB[("Managed PostgreSQL + PostGIS (Relational, Spatial & Append-Only Audit Store)")]
        OBJ_STORE[("Object Storage Service (Local Media Store / Cloudinary CDN)")]
        MAIL_SVC["Email Delivery Service (Console Sink / SMTP Server)"]
    end

    PUBLIC_WEB -->|"REST"| GATEWAY
    CITIZEN_WEB -->|"REST + Bearer JWT"| GATEWAY
    OPS_WEB -->|"REST + Bearer JWT"| GATEWAY
    ADMIN_WEB -->|"REST + Bearer JWT"| GATEWAY

    GATEWAY --> AUTH_RBAC
    AUTH_RBAC --> INGEST
    AUTH_RBAC --> WORKFLOW
    AUTH_RBAC --> GEO_SEARCH
    AUTH_RBAC --> SLA_ENGINE
    AUTH_RBAC --> NOTIF_HUB
    AUTH_RBAC --> ADMIN_GOV

    SCHEDULER -->|"Periodic Scan"| SLA_ENGINE
    INGEST --> SLA_ENGINE
    INGEST --> NOTIF_HUB
    WORKFLOW --> SLA_ENGINE
    WORKFLOW --> NOTIF_HUB
    SLA_ENGINE --> NOTIF_HUB

    INGEST -->|"Validated Media"| OBJ_STORE
    WORKFLOW -->|"Resolution Evidence"| OBJ_STORE
    NOTIF_HUB -->|"Post-Commit Dispatch"| MAIL_SVC

    INGEST -->|"ACID TX + Spatial Point"| DB
    WORKFLOW -->|"State + Immutable Events"| DB
    GEO_SEARCH -->|"ILIKE + PostGIS ST_DWithin"| DB
    SLA_ENGINE -->|"Deadlines + Escalations"| DB
    NOTIF_HUB -->|"In-App Alerts"| DB
    ADMIN_GOV -->|"Config + Audit Logs"| DB

    DB --> REDACTION
    REDACTION -->|"Sanitized / Role-Scoped Payloads"| GATEWAY
```

---

## 2. Core System Flows

### A. Synchronous Operational Flow (Report → Route → Resolve)
1. **Client Request:** The React SPA sends JSON or multipart requests with a stateless JWT `Bearer` access token (automatically refreshed via a refresh token when expired).
2. **Gateway & RBAC:** The API Gateway validates token signatures, checks account status, and enforces role and department boundaries before any business logic runs.
3. **Media Validation & Upload:** Supporting issue photos and resolution proof images are validated by binary file signature and size limits, then persisted through a storage abstraction (local volume in development or Cloudinary in cloud deployments).
4. **Transactional Persistence:** Complaint records, human-readable tracking IDs, WGS84 geospatial coordinates, deterministic category-to-department routing, calculated SLA deadlines, and append-only timeline/notification events are committed together in a single ACID database transaction.
5. **Privacy-Safe Projection:** Outgoing responses pass through role-specific data projections — public consumers receive approximate coordinates and sanitized timelines with zero personal data, while municipal teams see operational contact and assignment details for their own department.

### B. Asynchronous Governance & Notification Flow (SLA Monitoring & Escalation)

```mermaid
sequenceDiagram
    participant Scheduler as Background SLA Scheduler
    participant SLA as SLA & Escalation Engine
    participant DB as PostgreSQL + PostGIS
    participant Notif as Notification Dispatcher
    participant Mail as Email Service

    loop Every Configured Interval
        Scheduler->>SLA: Trigger active complaint scan
        SLA->>DB: Query open complaints with active SLA deadlines
        alt Approaching Deadline Threshold Reached (75%)
            SLA->>DB: Mark warning sent (idempotent) & write in-app alerts
            SLA->>Notif: Notify Department Supervisor & Assigned Staff
        else Resolution Deadline Breached (Level 1)
            SLA->>DB: Record Level 1 escalation & public timeline event
            SLA->>Notif: Notify Department Supervisor & Citizen
        else Extended Breach Past L2 Window (Level 2)
            SLA->>DB: Record Level 2 escalation & public timeline event
            SLA->>Notif: Notify Higher Officials & Municipal Admins
        end
        Notif->>Mail: Deliver email alerts outside main DB transaction
    end
```

---

## 3. Key System Design Principles

| Design Pillar | Architectural Choice | Why It Fits LOK App |
|---|---|---|
| **Client-Agnostic API** | Standalone REST API + stateless JWT (`access` + `refresh`) | Both the React Web SPA and the upcoming Android Mobile App (`v0.5`) share 100% of backend rules without duplicating logic. |
| **Unified Relational + Spatial DB** | Managed PostgreSQL 16 with **PostGIS** (`GEOGRAPHY(Point, 4326)` + GiST index) | Combines strict ACID transactions for workflow/audit integrity with meter-accurate radius search, nearby duplicate checks (`v0.3`), and hotspot clustering (`v0.4`). |
| **CQRS-Style Privacy Views** | Separate output projections over a single operational store | Guarantees public transparency never leaks citizen identity or exact doorstep GPS pins, while preserving exact coordinates in PostGIS for spatial queries. |
| **Append-Only Auditability** | Mutable current state + immutable history streams | Fast operational queue queries on current status, backed by permanent audit trails for status changes, staff assignments, SLA escalations, and admin config edits. |
| **Pluggable Infrastructure** | Adapter pattern for Object Storage & Email Delivery | Local zero-dependency development works out-of-the-box and switches to Cloudinary and SMTP solely via environment configuration. |
| **Post-Commit Side Effects** | Database commit first, external email dispatch second | External network or SMTP latency/failures can never corrupt or roll back core civic complaint transactions. |

---

## 4. Architecture Roadmap Across Releases

| Release | Status | High-Level Architectural Scope |
|---|---|---|
| **`v0.1`** | Completed | Core REST API, 5-role JWT RBAC, PostGIS spatial storage, Object Storage adapter, 7-state workflow engine, PII-redacted public search, React + Leaflet Web SPA |
| **`v0.2`** | **Current** | Configurable SLA policy engine, periodic background SLA scheduler, multi-level auto-escalation, in-app + email Notification Dispatcher, Admin Governance Console & audit trail |
| **`v0.3`** | Next | **Intelligence Tier:** Spatio-temporal + text similarity Duplicate Detection engine and Assistive AI Classification/Routing service with confidence guardrails & human override |
| **`v0.4`** | Planned | **Strategic Analytics Tier:** Read-optimized SQL/PostGIS aggregation pipeline and Higher Official Analytics & Geospatial Hotspot Dashboard |
| **`v0.5`** | Planned | **Mobile Client Tier:** React Native (Expo) Citizen Android App consuming the existing REST API Gateway, JWT auth, camera upload, and GPS endpoints |
