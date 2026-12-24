# 08 — Municipal Admin Console, Audit Logs & v0.2 Web UI (`FR-12`, `FR-07`, `FR-09`)

This guide explains **what Municipal Administrators can manage**, **how every config change is audited**, and **how the new Notification Bell and SLA status badges work in the web app**.

---

## 1. The 5-Tab Admin Console (`/admin`)

Only accounts with role **`MUNICIPAL_ADMIN`** (demo: `admin@lokapp.in` / `Password@123`) can open `/admin` or call `/api/v1/admin/*`. Every other role receives **`403 Forbidden`**.

| Tab | What You Can Do | FRS |
|---|---|---|
| **Departments** | Create new departments (e.g., `WATER`), activate or deactivate them | `FR-12.1` |
| **Categories & Routing** | Add new issue categories and instantly remap which department receives reports for each category | `FR-12.4`, `FR-12.5` |
| **Staff & Accounts** | Create municipal staff, supervisor, admin, or official accounts; activate/deactivate accounts (self-deactivation & self-demotion are blocked for safety) | `FR-12.2`, `FR-12.3` |
| **SLA & Escalation Rules** | View, create, enable/disable SLA policies (Category → Department → Global Fallback), and trigger an immediate **`Run SLA Scan Now`** | `FR-12.6`, `FR-07` |
| **Audit Logs** | Read-only chronological log of every admin change (`DEPARTMENT_CREATED`, `CATEGORY_MAPPING_UPDATED`, `USER_ACCOUNT_CREATED`, `SLA_RULE_UPDATED`, etc.) | `FR-12.7`, `NFR-07` |

---

## 2. Web Notification Bell & Live SLA Badges

- **Notification Bell (`Navbar`):** Visible to every signed-in user. Polls `/api/v1/notifications` every 30 seconds, shows the unread badge count, marks single or all notifications read, displays **`Email sent`** confirmation tags, and jumps straight to the linked complaint when clicked.
- **SLA Badges (`SlaBadge.tsx`):** Shown across the **Public Feed**, **Public Detail**, **Citizen My Complaints**, **Staff Queue**, and **Staff Detail** pages:
  - Green: **`SLA: 22.5h left`** or **`Within SLA`**
  - Amber: **`Approaching SLA · 3.5h left`**
  - Red: **`Overdue 2.0h · L1`** / **`L2`** (with full Escalation History panel in Staff Detail!)
  - Orange: **`Resolved Late (+1.5h)`**

---

## 3. Admin API Endpoints Added in v0.2 Part 2

| Method | Endpoint | What it does |
|---|---|---|
| `GET` / `POST` / `PATCH` | `/api/v1/admin/departments[/{id}]` | List, create, update, or toggle departments |
| `GET` / `POST` / `PATCH` | `/api/v1/admin/categories[/{id}]` | List, create, remap, or toggle issue categories |
| `GET` / `POST` / `PATCH` | `/api/v1/admin/users[/{id}]` | List, create, update roles/departments, or disable user accounts |
| `GET` / `POST` / `PATCH` | `/api/v1/admin/sla-rules[/{id}]` | List, create, update targets, or toggle SLA escalation rules |
| `GET` | `/api/v1/admin/audit-logs` | Filterable viewer of immutable administrative activity logs |
