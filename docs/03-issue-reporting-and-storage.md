# 03 — Civic Issue Reporting & Photo Storage (`FR-02`, `FR-03.5`, `NFR-05`)

This guide explains **how a citizen submits a civic issue report**, **how uploaded photos are kept safe**, and **how the complaint is automatically routed to the right department** in simple words.

---

## 1. Photo Security & Storage Adapter (`NFR-05`)

When someone attaches a photo to a complaint, we never blindly trust the filename or file type sent by the browser or phone. Instead, our storage service (`backend/app/services/storage.py`) checks the file in two steps:

1. **Size limit check:** Rejects empty files (`400`) and files larger than `MAX_UPLOAD_SIZE_MB` (default **8 MB**, returns `413`).
2. **Magic-byte signature check:** Reads the very first bytes inside the file to confirm it is genuinely a **JPEG**, **PNG**, or **WEBP** image. If someone renames a script or HTML page to `photo.jpg`, it is rejected immediately (`400`) before touching disk or cloud storage.

### Swapping between Local Disk & Cloudinary
Our route code only talks to a shared `BaseStorageAdapter` interface:
- **`STORAGE_PROVIDER=local`** *(default for offline dev)*: Saves photos safely inside `backend/uploads/reports/` with a random UUID filename and serves them at `/uploads/...`.
- **`STORAGE_PROVIDER=cloudinary`**: Uploads the validated image directly to Cloudinary using your `.env` credentials (`CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`).

> **Rollback safety:** If saving the complaint row to PostgreSQL fails *after* a photo was already uploaded, the backend automatically deletes that orphan photo so storage stays clean.

---

## 2. Step-by-Step: What Happens When a Citizen Submits a Report

```mermaid
flowchart TD
    A["Citizen sends title, description, category, GPS pin & optional photo"] --> B["Validate fields & GPS coordinates (-90..90 lat, -180..180 lon)"]
    B --> C["Verify selected category & department are active"]
    C --> D["Validate & save photo via Storage Adapter (if attached)"]
    D --> E["Generate unique tracking ID (e.g., LOK-2026-00001)"]
    E --> F["Save complaint with PostGIS POINT(longitude latitude)"]
    F --> G["Auto-route to category's default department (FR-03.5)"]
    G --> H["Write 2 permanent timeline events: SUBMITTED & ROUTED"]
```

Key guarantees inside **one database transaction**:
- **Collision-free Tracking ID (`BR-01`):** Uses the PostgreSQL sequence `complaint_tracking_seq` to generate readable IDs like `LOK-2026-00001`, so two simultaneous submissions never collide.
- **Exact PostGIS Location (`BR-02`):** Coordinates are stored as `GEOGRAPHY(Point, 4326)` in standard `POINT(longitude latitude)` order so future radius filters, duplicate checks (`v0.3`), and hotspot maps (`v0.4`) work accurately in meters.
- **Deterministic Routing (`FR-03.5`):** Because AI assistance arrives in `v0.3`, every report is immediately routed to the mapped department (e.g., *Potholes* -> *Roads & Public Works*) so the system always works reliably even without AI.
- **Clean Citizen Timeline (`FR-05.4`, `FR-05.5`):** Two permanent events (`COMPLAINT_SUBMITTED` and `DEPARTMENT_ROUTED`) are logged right away. Internal IDs like `actor_id`, `uploaded_by_id`, and `storage_key` are stripped from outgoing DTOs.

---

## 3. Endpoints Built in Section 3

| Method | Endpoint | Access | What it does |
|---|---|---|---|
| `GET` | `/api/v1/categories` | Public | Lists active issue categories and their mapped default departments so forms and filters stay dynamic |
| `POST` | `/api/v1/complaints` | `CITIZEN` only | Submits a new complaint (`multipart/form-data`) with optional `photo`, generates `LOK-YYYY-NNNNN`, routes to department, and logs initial events |
| `GET` | `/api/v1/complaints/mine` | `CITIZEN` only | Lists all complaints filed by the logged-in citizen (newest first), with optional `?status=...` filter |
| `GET` | `/api/v1/complaints/mine/{identifier}` | `CITIZEN` only | Fetches full complaint details (photos + timeline) by UUID or tracking code — strictly scoped so a citizen can never view another citizen's private record via `/mine` |
