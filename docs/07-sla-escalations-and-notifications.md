# 07 — SLA Rules, Auto-Escalation & Notifications (`FR-07`, `FR-09`)

This guide explains **how complaint deadlines are calculated**, **how overdue complaints automatically escalate**, and **how in-app & email notifications work** in simple words.

---

## 1. How SLA Rules Work (`FR-07.1`–`FR-07.3`, `BR-06`)

There is no single hardcoded 48-hour deadline. Instead, `sla_rules` stores configurable policies, and when a citizen submits (or reopens) a complaint, LOK App picks the **most specific active rule**:

1. **Category-specific rule** *(e.g. Garbage = 4h response / 24h resolution, Streetlights = 6h / 36h, Potholes = 12h / 72h)*
2. **Department-wide rule** *(if no category rule exists)*
3. **Global fallback rule** *(`General Municipal Fallback SLA`: 12h / 48h)*

Every complaint stores:
- `response_due_at` & `resolution_due_at`
- `first_responded_at` *(stamped automatically on the first staff/supervisor action)*
- `sla_status` computed live: `ON_TRACK`, `APPROACHING_DEADLINE`, `OVERDUE`, `MET`, `BREACHED_RESOLVED`, or `EXEMPT` (for rejected complaints).

---

## 2. How the Background SLA Worker Escalates Delays (`FR-07.4`–`FR-07.8`)

When FastAPI starts (with `SLA_WORKER_ENABLED=true`), a lightweight background task runs every `SLA_WORKER_INTERVAL_SECONDS` (default **60s**) and inspects active complaints:

1. **Approaching Deadline Warning (default 75% elapsed):**
   - Fires **once** per SLA window (`sla_approaching_notified_at` prevents duplicate spam).
   - Notifies the department's supervisors (and assigned staff if assigned).
2. **Level 1 Escalation (`0 -> 1`, Overdue):**
   - Triggered as soon as current time passes `resolution_due_at`.
   - Logs a permanent row in `complaint_escalations` and adds a public `SLA_ESCALATED` event to `complaint_events`.
   - Notifies department supervisors **and** informs the citizen.
3. **Level 2 Escalation (`1 -> 2`, Severely Overdue):**
   - Triggered when a complaint stays overdue past `escalate_to_official_after_hours` (e.g., `+24h` after deadline).
   - Logs a second row in `complaint_escalations`, adds another `SLA_ESCALATED` event, and notifies **Higher Officials & Municipal Admins**.

Supervisors, Admins, and Higher Officials can also trigger an immediate scan via **`POST /api/v1/sla/evaluate`**.

---

## 3. Event-Driven Notifications & Email Adapter (`FR-09`)

Every key event writes a row to the `notifications` table inside the main DB transaction, and dispatches an email **after** commit so email delays can never corrupt complaint data:

- **Citizen** is notified on: Submission (`COMPLAINT_SUBMITTED`), Status/Assignment changes (`STATUS_UPDATED`), Resolution (`COMPLAINT_RESOLVED`), Rejection (`COMPLAINT_REJECTED`), and SLA Breaches (`SLA_BREACHED`).
- **Municipal Staff** is notified on: New Assignment (`STAFF_ASSIGNED`), Reopened Complaint, and Approaching Deadline (`SLA_APPROACHING`).
- **Supervisors / Higher Officials** are notified on: Approaching Deadline, Level 1 Escalation, and Level 2 Escalation.

### Email Providers (`.env`)
- **`EMAIL_PROVIDER=console`** *(default)*: Logs emails cleanly with zero external credentials needed.
- **`EMAIL_PROVIDER=smtp`**: Sends real emails over SMTP/TLS using `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL`.

---

## 4. Endpoints Added in v0.2 Part 1

| Method | Endpoint | Access | What it does |
|---|---|---|---|
| `GET` | `/api/v1/notifications` | Any logged-in user | Lists the caller's notifications + `unread_count` (`?unread_only=true&limit=30`) |
| `POST` | `/api/v1/notifications/{id}/read` | Owner only | Marks one notification as read |
| `POST` | `/api/v1/notifications/read-all` | Any logged-in user | Marks all unread notifications as read |
| `POST` | `/api/v1/sla/evaluate` | Supervisor, Admin, Higher Official | Runs an immediate SLA warning & escalation check |
