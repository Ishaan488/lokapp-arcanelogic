# 04 — Assignment, 7-State Lifecycle & Resolution (`FR-04`, `FR-05`, `FR-06`)

This guide explains **how municipal teams review, assign, reject, resolve, and reopen complaints** in simple words.

---

## 1. Department Boundaries & Workloads (`FR-04`)

Every municipal account belongs to one department (e.g., `SANITATION`, `ROADS`, or `ELECTRICAL`).
- **Department Queue (`GET /api/v1/staff/complaints`):** Supervisors and staff **only** see complaints routed to their own department. Trying to open or assign another department's complaint returns **`403 Forbidden`**.
- **My Workload (`GET /api/v1/staff/complaints/workload`):** Gives a field/department staff member a focused list of complaints currently assigned to them.
- **Assign / Reassign (`POST /api/v1/staff/complaints/{identifier}/assign`):**
  - Only **Department Supervisors** and **Municipal Admins** can assign complaints.
  - The target user **must** be an active `MUNICIPAL_STAFF` member in the **same department** as the complaint.
  - Every assignment or reassignment appends a permanent row to `complaint_assignments` and logs `STAFF_ASSIGNED` or `STAFF_REASSIGNED` in `complaint_events` (`BR-05`). Old history is never overwritten.

---

## 2. The Strict 7-State Lifecycle (`FR-05`)

Complaints cannot skip steps or jump randomly between statuses. Invalid transitions return **`409 Conflict`**.

```text
SUBMITTED
   ├──> UNDER_REVIEW (via /status)
   ├──> ASSIGNED     (via /assign)
   └──> REJECTED     (via /reject — requires explanation >= 10 chars)

UNDER_REVIEW
   ├──> ASSIGNED     (via /assign)
   ├──> IN_PROGRESS  (via /status)
   └──> REJECTED     (via /reject)

ASSIGNED
   ├──> IN_PROGRESS  (via /status — assigned staff or supervisor/admin)
   └──> REJECTED     (via /reject)

IN_PROGRESS
   ├──> RESOLVED     (via /resolve — notes >= 10 chars + optional proof photo)
   └──> REJECTED     (via /reject)

RESOLVED
   └──> REOPENED     (via citizen /mine/{id}/reopen — reason >= 10 chars)

REOPENED
   ├──> UNDER_REVIEW (via /status)
   ├──> ASSIGNED     (via /assign)
   ├──> IN_PROGRESS  (via /status)
   └──> REJECTED     (via /reject)

REJECTED  (terminal — cannot be assigned, transitioned, or reopened)
```

### Why separate endpoints for `/assign`, `/reject`, `/resolve`, and `/reopen`?
Each critical action has its own strict rules:
- **`/reject`** (`BR-09`): Requires a clear written explanation (at least 10 characters). Only Supervisors and Admins can reject complaints.
- **`/resolve`** (`FR-06`): Requires resolution notes (at least 10 characters), accepts an optional proof photograph (`RESOLUTION_EVIDENCE`, validated using the same magic-byte check from Section 3), and stamps `resolved_at`.
- **`/mine/{identifier}/reopen`** (`FR-05.9`, `FR-06.5`): Only the citizen who filed the complaint can reopen it, and **only** when it is `RESOLVED`. When reopened, `resolved_at` is cleared so it becomes active again, while **previous resolution notes, proof photos, and timeline events remain preserved forever** (`FR-06.6`).

Every single status update writes a permanent row to `complaint_events` inside the **same database transaction** (`BR-04`).

---

## 3. Endpoints Built in Section 4

| Method | Endpoint | Allowed Roles | What it does |
|---|---|---|---|
| `GET` | `/api/v1/staff/complaints` | Staff, Supervisor, Admin | Lists department queue with filters (`status`, `category_id`, `assigned_to_me`, `unassigned_only`, `assigned_staff_id`) |
| `GET` | `/api/v1/staff/complaints/workload` | Staff | Lists complaints assigned to the logged-in staff member |
| `GET` | `/api/v1/staff/complaints/{identifier}` | Staff, Supervisor, Admin | Full complaint details including reporter contact info, photos, assignment history, and full audit timeline |
| `POST` | `/api/v1/staff/complaints/{identifier}/assign` | Supervisor, Admin | Assigns or reassigns complaint to active staff in the same department (`ASSIGNED`) |
| `POST` | `/api/v1/staff/complaints/{identifier}/status` | Staff, Supervisor, Admin | Moves complaint to `UNDER_REVIEW` or `IN_PROGRESS` along allowed state transitions |
| `POST` | `/api/v1/staff/complaints/{identifier}/reject` | Supervisor, Admin | Rejects complaint with mandatory explanation (`REJECTED`) |
| `POST` | `/api/v1/staff/complaints/{identifier}/resolve` | Staff (assigned), Supervisor, Admin | Resolves an `IN_PROGRESS` complaint with notes and optional `evidence_photo` (`RESOLVED`) |
| `POST` | `/api/v1/complaints/mine/{identifier}/reopen` | Citizen (owner only) | Reopens a `RESOLVED` complaint with a reason while preserving prior resolution history (`REOPENED`) |
