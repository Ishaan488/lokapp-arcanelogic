# LOK App — Crowdsourced Civic Issue Reporting & Resolution System

LOK App connects citizens with municipal departments so local civic problems (such as uncollected garbage, potholes, and broken streetlights) can be reported with photos and GPS pins, routed to the right team, tracked transparently, and resolved with proof.

---

## Where to Start Reading

We build LOK App iteratively in **5 working versions (`v0.1` → `v0.5`)**. Every piece of the system is documented in simple words as it is built:

1. **[LOK_APP_PROGRESS.md](./LOK_APP_PROGRESS.md)** — Our live checklist of what is planned, what is currently being built, and what is verified working.
2. **[docs/SYSTEM_ARCHITECTURE.md](./docs/SYSTEM_ARCHITECTURE.md)** — Living visual system design & architecture diagrams (updated at every version release).
3. **[docs/01-architecture-and-database.md](./docs/01-architecture-and-database.md)** — Plain-English explanation of the project folder structure, database tables, PostGIS location storage, and the 7-stage complaint lifecycle.
4. **[docs/01-schema-v0.1.dbml](./docs/01-schema-v0.1.dbml)** — Interactive DBML schema file you can open in [dbdiagram.io](https://dbdiagram.io/d) or a VS Code DBML extension to visualize all tables and relationships.
5. **[docs/02-auth-and-rbac.md](./docs/02-auth-and-rbac.md)** — Plain-English guide to registration, login, JWT tokens, the 5 RBAC roles, and seeded test accounts.
6. **[docs/03-issue-reporting-and-storage.md](./docs/03-issue-reporting-and-storage.md)** — Plain-English guide to submitting reports, magic-byte photo security, Local/Cloudinary storage adapters, and automatic department routing.
7. **[docs/04-lifecycle-assignment-resolution.md](./docs/04-lifecycle-assignment-resolution.md)** — Plain-English guide to department queues, staff assignment history, the 7-stage lifecycle, rejection reasons, resolution proof, and citizen reopen.
8. **[docs/05-public-transparency-and-search.md](./docs/05-public-transparency-and-search.md)** — Plain-English guide to PII-free public complaint tracking, coordinate rounding, elapsed delay metrics, and PostGIS radius search.
9. **[docs/06-web-app-and-running-v0.1.md](./docs/06-web-app-and-running-v0.1.md)** — Plain-English guide to the React web app, starting both servers, and walking through the complete `v0.1` demo flow.
10. **[docs/07-sla-escalations-and-notifications.md](./docs/07-sla-escalations-and-notifications.md)** — Plain-English guide to configurable SLA rules, automatic Level 1/Level 2 escalations, and in-app/email notifications (`v0.2`).
11. **[docs/07-schema-v0.2.dbml](./docs/07-schema-v0.2.dbml)** — Updated 11-table DBML schema file for `v0.2` (visualize in [dbdiagram.io](https://dbdiagram.io/d)).
12. **[docs/08-admin-governance-and-v0.2-ui.md](./docs/08-admin-governance-and-v0.2-ui.md)** — Plain-English guide to the Admin Console (`/admin`), Notification Bell, SLA badges, and administrative audit logs.

---

## Repository Layout

```text
lokapp-arcanelogic/
├── backend/                 # Python + FastAPI REST API (serves both Web & future Android app)
│   ├── alembic/             # Database migrations (version-controlled table changes)
│   ├── app/
│   │   ├── api/             # REST API route handlers
│   │   ├── core/            # App settings, environment config, security helpers
│   │   ├── db/              # Database connection & SQLAlchemy base setup
│   │   ├── models/          # PostgreSQL + PostGIS table definitions
│   │   ├── schemas/         # Pydantic request/response DTOs (strips private data for public views)
│   │   └── services/        # Core business rules (state machine, storage adapters, routing)
│   ├── scripts/             # Utility scripts (e.g., seeding initial departments, categories & test users)
│   ├── .env.example         # Template for your database & Cloudinary credentials
│   └── requirements.txt     # Python packages
├── docs/                    # Simple, plain-English documentation for every module we build
├── web/                     # React + TypeScript + Vite + Tailwind + Leaflet web app (v0.1)
└── LOK_APP_PROGRESS.md      # Live build checklist across v0.1 → v0.5
```

---

## Tech Stack Overview

- **Backend:** Python, FastAPI, SQLAlchemy 2.0, GeoAlchemy2, Alembic, Pydantic v2
- **Database:** Managed PostgreSQL + PostGIS (Neon or Supabase)
- **Web App:** React, TypeScript, Vite, Tailwind CSS, Leaflet + OpenStreetMap
- **Image Storage:** Storage Adapter (`local` folder during offline dev, or `Cloudinary` via `.env`)
- **Android App (`v0.5`):** React Native (Expo) consuming the exact same FastAPI endpoints
