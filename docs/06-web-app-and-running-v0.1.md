# 06 — Web Application & Running v0.1 End-to-End

This guide explains **how the React web app is structured** and **how to start and demo the entire working `v0.1` system** in simple words.

---

## 1. How `web/` Is Organized

```text
web/src/
├── types/api.ts          # TypeScript types matching FastAPI DTOs (reusable in Expo Android v0.5!)
├── lib/
│   ├── api.ts            # Shared fetch helper: attaches JWT Bearer token & auto-refreshes on 401
│   └── status.ts         # Human-friendly labels, badge colors & map pin colors for all 7 statuses
├── context/AuthContext.tsx # Keeps logged-in user profile synced across the whole app
├── components/
│   ├── Navbar.tsx        # Role-aware top navigation (Guest, Citizen, Staff/Supervisor, Official)
│   ├── CivicMap.tsx      # Reusable OpenStreetMap + Leaflet map (pins, click-to-pick, PostGIS radius circle)
│   ├── StatusBadge.tsx   # Color-coded status pill
│   ├── Timeline.tsx      # Chronological complaint history (with actor names for municipal staff)
│   └── ProtectedRoute.tsx # Redirects guests to /login and blocks unauthorized roles
└── pages/
    ├── PublicFeedPage.tsx         # / — Search, filters, PostGIS radius map & public cards
    ├── PublicDetailPage.tsx       # /complaints/:id — PII-free complaint details & timeline
    ├── LoginPage.tsx              # /login — Sign in + 1-click Quick-Fill demo accounts
    ├── RegisterPage.tsx           # /register — Citizen self-registration
    ├── ProfilePage.tsx            # /profile — Edit full name & phone
    ├── ReportIssuePage.tsx        # /report — Submit complaint with photo + map/GPS pin
    ├── MyComplaintsPage.tsx       # /my/complaints — Citizen's submitted reports list
    ├── MyComplaintDetailPage.tsx  # /my/complaints/:id — Track status & reopen resolved issues
    ├── StaffQueuePage.tsx         # /portal — Department queue & "My Assigned Workload"
    └── StaffComplaintDetailPage.tsx # /portal/complaints/:id — Assign, update status, resolve or reject
```

---

## 2. How to Start LOK App v0.1 Locally

Open **two terminals** from the project root (`lokapp-arcanelogic/`):

### Terminal 1 — Start the FastAPI Backend (`http://localhost:8000`)
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
- Interactive API docs: **`http://localhost:8000/docs`**
- Health check: **`http://localhost:8000/api/v1/health`**

### Terminal 2 — Start the React Web App (`http://localhost:5173`)
```powershell
cd web
npm run dev
```
*(Optional: copy `web/.env.example` to `web/.env` if your backend runs on a custom URL.)*

---

## 3. 2-Minute End-to-End Demo Walkthrough

1. **Report as Citizen:** Go to `/login`, click **Citizen** under Quick-Fill Demo Accounts, sign in, open **Report Issue**, choose **Potholes & Damaged Roads**, click the map to drop a pin, attach an image, and submit. Copy the generated `LOK-2026-xxxxx` tracking ID.
2. **Assign as Supervisor:** Log out, log in with **Roads Supervisor**, open **Department Portal**, click **Manage →** on the new complaint, click **Mark Under Review**, and assign **Kiran Patel (Roads Staff)**.
3. **Resolve as Staff:** Log out, log in with **Roads Staff**, open **My Assigned Workload**, click **Start Work (In Progress)**, enter resolution notes, optionally upload a proof photo, and click **Mark Resolved**.
4. **Verify Public Transparency:** Log out, open **Public Feed** (`/`), click the complaint card or map pin, and confirm both photos and the full timeline appear — with **zero** citizen/staff emails, names, or exact doorstep GPS pins exposed!
5. **Reopen as Citizen:** Log back in as **Citizen**, open **My Complaints → View Timeline → Still Not Fixed? Reopen Complaint**, submit a reason, and confirm status moves to `REOPENED` while old resolution proof stays preserved.
