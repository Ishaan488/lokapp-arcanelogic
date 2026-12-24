# 05 — Public Transparency, Search & Privacy (`FR-08`, `BR-07`, `NFR-04`)

This guide explains **what anyone on the internet can see without logging in**, **how citizen and staff privacy is protected**, and **how search and PostGIS radius filters work** in simple words.

---

## 1. Public Visibility vs. Personal Privacy

Civic transparency works best when citizens can see neighborhood issues moving toward resolution — without exposing who filed the report or where someone lives.

| Shown Publicly | Hidden / Stripped From All Public APIs |
|---|---|
| Unique tracking ID (`LOK-2026-00001`) | Reporter name, email, phone, and `citizen_id` |
| Title, description, category & responsible department | Assigned staff name, email, and `assigned_staff_id` |
| Approximate location (rounded to **3 decimal places**, ~110m block) | Exact 6-decimal doorstep GPS pin |
| Optional human-readable landmark (`Central Park North Gate`) | Assignment history (`complaint_assignments`) & internal user IDs |
| Issue & resolution proof photos | `uploaded_by_id`, `actor_id`, and internal `storage_key` |
| Chronological public status timeline & `elapsed_hours` | Any event marked `is_public = false` |

This separation is enforced by dedicated Pydantic schemas (`PublicComplaintSummaryOut` and `PublicComplaintDetailOut`) in `backend/app/schemas/complaint.py` — public endpoints never serialize raw database models.

---

## 2. How Search, Filtering & Location Radius Work (`FR-08.3`, `FR-08.4`)

On `GET /api/v1/public/complaints`, visitors can combine any of these filters freely:
- **Keyword (`?q=`):** Safely searches `tracking_code`, `title`, `description`, and `address_landmark` (case-insensitive, with SQL `%` and `_` wildcards escaped).
- **Category & Department:** `?category_slug=potholes` or `?department_code=ROADS` (or exact UUIDs).
- **Status:** `?status=IN_PROGRESS` (any of the 7 lifecycle states).
- **Landmark text:** `?location_text=Connaught`.
- **PostGIS Map Radius:** `?lat=28.6315&lon=77.2167&radius_meters=1500`
  - Even though public JSON responses round displayed coordinates to 3 decimals for privacy, PostgreSQL + PostGIS runs `ST_DWithin` against the indexed exact `GEOGRAPHY(Point, 4326)` column to return every complaint truly within that meter radius!
  - Both `lat` and `lon` must be supplied together (`422` otherwise).
- **Pagination:** `?limit=20&offset=0` (max `limit=100`).

### How `elapsed_hours` is calculated (`FR-08.6`)
- **Open / active complaints:** Hours elapsed since submission until *now*.
- **Resolved complaints:** Exact hours taken from submission to `resolved_at`.
- **Rejected complaints:** Hours from submission to `updated_at`.

---

## 3. Endpoints Built in Section 5

| Method | Endpoint | Access | What it does |
|---|---|---|---|
| `GET` | `/api/v1/public/departments` | Public | Lists active municipal departments for filter dropdowns |
| `GET` | `/api/v1/public/complaints` | Public | Paginated list of sanitized complaints with keyword, category, department, status, landmark, and PostGIS radius filters |
| `GET` | `/api/v1/public/complaints/{identifier}` | Public | Full public complaint view (photos, approximate map pin, elapsed hours, and chronological progress timeline) by UUID or tracking code |
