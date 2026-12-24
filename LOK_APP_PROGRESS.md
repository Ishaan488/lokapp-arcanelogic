# LOK App — Iterative Build & Progress Tracker

Use this checklist to track what is built and verified working across each version.  
Check off (`- [x]`) an item **only** when it works end-to-end and has been tested.  
Living Architecture Diagram: **[docs/SYSTEM_ARCHITECTURE.md](./docs/SYSTEM_ARCHITECTURE.md)** *(keep updated as each version is built)*

---

## Locked Tech Stack

| Layer | Choice |
|---|---|
| **Backend API** | Python + FastAPI, SQLAlchemy 2.0, GeoAlchemy2, Alembic, Pydantic v2 |
| **Auth** | JWT Bearer (`access` + `refresh` tokens) — works seamlessly across Web SPA & Expo Android |
| **Database** | Managed Cloud PostgreSQL + PostGIS (Supabase / Neon) |
| **Web Frontend** | React + TypeScript + Vite + Tailwind CSS + Leaflet / OpenStreetMap |
| **Media Storage** | Storage Adapter Pattern (`local` dev fallback + `Cloudinary` provider via `.env`) |
| **Android App (v0.5)** | React Native (Expo) — shares TypeScript API contracts with Web |

---

## Release Summary

- [x] **v0.1 — The Core Spine** *(Report-to-Resolution MVP: Backend + Web)*
- [x] **v0.2 — Governance, SLAs, Notifications & Admin Operations**
- [ ] **v0.3 — Intelligence Layer** *(Duplicate Detection + Assistive AI)*
- [ ] **v0.4 — Strategic Layer** *(Analytics & Geospatial Hotspots)*
- [ ] **v0.5 — Citizen Android Application**

---

## v0.1 — The Core Spine *(Backend + Web MVP)*

### 1. Database & Foundation
- [x] Configure PostgreSQL with PostGIS extension (`GEOGRAPHY(Point, 4326)`)
- [x] Create core tables: `users`, `departments`, `categories`, `complaints`, `complaint_media`
- [x] Create append-only history tables: `complaint_events` (status/audit log) and `complaint_assignments`
- [x] Seed initial categories (`Garbage`, `Potholes`, `Streetlights`), departments, category-to-department mappings, and test role accounts

### 2. Authentication & Role-Based Access Control (`FR-01`)
- [x] Citizen registration, login, logout, and basic profile endpoints
- [x] Secure session / JWT authentication (`FR-01.3`, `NFR-03`)
- [x] Role-based authorization middleware (`Citizen`, `Municipal Staff`, `Department Supervisor`, `Municipal Administrator`, `Higher Official`) (`FR-01.5`, `FR-01.6`)

### 3. Civic Issue Reporting & Media Handling (`FR-02`, `FR-03.5`)
- [x] Secure image upload validation (type, size) and storage (`NFR-05`)
- [x] Submit complaint API (title, description, category, image, GPS/map coordinates, mandatory field validation) (`FR-02.1`–`FR-02.4`)
- [x] Unique human-readable / trackable complaint ID generation (`FR-02.5`, `BR-01`)
- [x] Deterministic routing to the mapped department on submission (`FR-03.5`)
- [x] Citizen "My Complaints" list and detail endpoints (`FR-02.7`, `FR-08.7`)

### 4. Assignment, 7-State Lifecycle & Resolution (`FR-04`, `FR-05`, `FR-06`)
- [x] Department complaint queue and staff assigned-workload APIs (`FR-04.1`, `FR-04.5`, `FR-04.6`)
- [x] Supervisor assign and reassign complaint APIs with assignment history (`FR-04.2`–`FR-04.4`, `BR-05`)
- [x] Strict lifecycle state machine (`Submitted`, `Under Review`, `Assigned`, `In Progress`, `Resolved`, `Reopened`, `Rejected`) (`FR-05.1`–`FR-05.3`, `BR-03`)
- [x] Transactional status history & audit logging (timestamp + acting user) on every update (`FR-05.4`, `FR-05.5`, `BR-04`)
- [x] Mandatory explanation check when rejecting a complaint (`FR-05.8`, `BR-09`)
- [x] Staff resolution submission with resolution notes, timestamp, and evidence photo (`FR-06.1`–`FR-06.3`, `FR-06.6`)
- [x] Citizen resolution review and reopen complaint API (`FR-05.9`, `FR-06.4`, `FR-06.5`)

### 5. Public Transparency & Tracking (`FR-08`)
- [x] Public complaint response DTOs that strip all personal/sensitive citizen data (`FR-08.8`, `BR-07`, `NFR-04`)
- [x] Public complaint listing and detail view with chronological progress history (`FR-05.7`, `FR-08.1`, `FR-08.2`, `FR-08.5`, `FR-08.6`)
- [x] Search and filter complaints by category, status, and location (`FR-08.3`, `FR-08.4`)

### 6. Web Interface (v0.1 Scope) (`NFR-01`)
- [x] Public complaint browser, filters, map view, and complaint timeline page
- [x] Citizen auth pages, complaint submission form (photo + GPS/map pin), and "My Complaints" tracking/reopen UI
- [x] Staff & Supervisor portal: department queue, staff assignment, status transition controls, rejection modal, and resolution evidence upload

### 7. v0.1 Working Verification
- [x] End-to-end flow verified: Citizen submits complaint -> routed to department -> supervisor assigns staff -> staff resolves with photo -> citizen & public view timeline with zero PII leaked

---

## v0.2 — Governance, SLAs, Notifications & Admin Operations

### 1. SLA & Escalation Engine (`FR-07`)
- [x] Create `sla_rules` and `complaint_escalations` tables
- [x] Calculate response/resolution deadlines automatically on complaint submission using configured rules (`FR-07.1`–`FR-07.3`, `BR-06`)
- [x] Background scheduled worker to flag complaints approaching deadlines and overdue complaints (`FR-07.4`, `FR-07.5`)
- [x] Configurable escalation execution and escalation history logging (`FR-07.6`–`FR-07.8`, `BR-10`)
- [x] Expose deadline and delay status across staff, supervisor, citizen, and public views (`FR-07.9`, `FR-08.6`)

### 2. Notifications (`FR-09`)
- [x] Create `notifications` table and event-driven notification service (`FR-09.6`)
- [x] Notify citizens on complaint submission, status changes, resolution, and rejection (`FR-09.1`–`FR-09.3`)
- [x] Notify municipal staff on new assignments (`FR-09.4`)
- [x] Notify supervisors on approaching deadlines and SLA breaches (`FR-07.6`, `FR-09.5`)
- [x] Web in-app notification center + email delivery integration

### 3. Department & Administrative Management (`FR-12`)
- [x] Admin CRUD for departments (`FR-12.1`)
- [x] Admin management for municipal staff accounts, roles, and permissions (`FR-12.2`, `FR-12.3`)
- [x] Admin configuration for issue categories and category-to-department mappings (`FR-12.4`, `FR-12.5`)
- [x] Admin configuration UI/APIs for SLA targets and escalation rules (`FR-12.6`)
- [x] Administrative activity audit logging and log viewer (`FR-12.7`, `NFR-07`)

### 4. v0.2 Working Verification
- [x] End-to-end flow verified: Admin updates SLA/mapping rule -> new complaint receives deadline -> overdue complaint escalates automatically and notifies supervisor & citizen

---

## v0.3 — Intelligence Layer *(Duplicate Detection & Assistive AI)*

### 1. Duplicate Complaint Detection (`FR-10`)
- [ ] Spatial + temporal + category + text similarity query (`PostGIS ST_DWithin`) on complaint submission (`FR-10.1`, `FR-10.2`)
- [ ] Database relationship linking duplicate reports to a primary complaint without discarding citizen submissions (`FR-10.4`, `FR-10.5`)
- [ ] Supervisor API and UI to review potential duplicates, link to primary complaint, or dismiss (`FR-10.3`)

### 2. AI-Based Issue Classification & Routing (`FR-03`)
- [ ] AI classification service analysing complaint description and/or image (`FR-03.1`, `FR-03.2`)
- [ ] Confidence threshold check so uncertain predictions are never treated as verified facts (`FR-03.7`)
- [ ] Department routing recommendation with automatic fallback to manual routing when AI is offline or low-confidence (`FR-03.3`, `FR-03.5`)
- [ ] Staff/Supervisor UI and API to inspect, accept, or override AI classification and retain final classification record (`FR-03.4`, `FR-03.6`, `BR-08`)

### 3. v0.3 Working Verification
- [ ] End-to-end flow verified: Nearby similar issue is flagged for duplicate linking; AI predicts category/department with confidence score and human override works cleanly
- [ ] Update `docs/SYSTEM_ARCHITECTURE.md` with v0.3 Duplicate Detection & Assistive AI components

---

## v0.4 — Strategic Layer *(Analytics & Geospatial Hotspots)*

### 1. Analytics Backend & Aggregations (`FR-11`)
- [ ] KPI summary endpoint: total, pending, resolved, rejected, overdue, and average resolution time (`FR-11.2`)
- [ ] Departmental performance and SLA compliance comparison endpoint (`FR-11.2`, `FR-11.6`)
- [ ] Time-series complaint trend analysis endpoint (`FR-11.3`)
- [ ] Geospatial complaint distribution, hotspot detection, and recurring location queries (`FR-11.4`, `FR-11.5`, `FR-11.7`)
- [ ] Unified analytics filters by date range, category, geographic area, and department (`FR-11.8`)
- [ ] Realistic test data seeder to validate trend charts and geographic hotspots

### 2. Higher Officials Analytics Dashboard UI (`FR-11.1`, `FR-11.9`)
- [ ] KPI overview cards and filter bar
- [ ] Complaint trend charts and departmental comparison views
- [ ] Interactive geospatial map / heatmap showing civic issue hotspots and recurring problem zones

### 3. v0.4 Working Verification
- [ ] End-to-end flow verified: Higher Official logs in, filters analytics by time/category/department/location, and views accurate metrics and map hotspots
- [ ] Update `docs/SYSTEM_ARCHITECTURE.md` with v0.4 Strategic Analytics & Hotspot components

---

## v0.5 — Citizen Android Application (`NFR-02`)

### 1. Android Core & Authentication
- [ ] Android app setup, networking layer, and secure auth token storage
- [ ] Citizen registration, login, logout, and profile management screens (`FR-01`)

### 2. Mobile Reporting, Tracking & Notifications
- [ ] Camera capture and gallery image picker with upload validation (`FR-02.2`)
- [ ] Device GPS location capture + manual map pin selection (`FR-02.3`)
- [ ] Complaint submission screen displaying generated Complaint ID (`FR-02.1`, `FR-02.5`)
- [ ] "My Complaints" list, status history timeline, resolution evidence viewer, and reopen action (`FR-02.7`, `FR-05.6`, `FR-06.4`, `FR-06.5`)
- [ ] Public complaints feed with search and filters (`FR-08.1`–`FR-08.5`)
- [ ] Mobile in-app notification list and push notification integration (`FR-09`)

### 3. v0.5 Working Verification
- [ ] End-to-end flow verified: Citizen submits photo + GPS complaint from Android -> staff updates status on Web Portal -> citizen receives notification and tracks resolution on Android
- [ ] Update `docs/SYSTEM_ARCHITECTURE.md` with v0.5 Citizen Android Application architecture
