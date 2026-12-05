# PRIDE Central MIS — Project Context & Technical Reference

> **Purpose:** Authoritative technical reference for the **PRIDE** (waste collection service in Bengaluru) codebase in this workspace. Every detail below is verified directly from the repository source files. Items not present or not verifiable from the workspace are marked **UNKNOWN** or **NOT IMPLEMENTED**.

---

## 1. Project Overview

**PRIDE** is a household recyclable waste-collection platform operating in Bengaluru, run by **BBC Media Action**, **Saamuhika Shakti**, and **Hasiru Dala**, and built by **InDev Consultancy** (documented as Version 3 in `README.md`).

The platform coordinates four participant groups:
- **Households:** Book pickups, receive collector details and OTPs, rate visits, ask questions, and answer persona-targeted questionnaires via **WhatsApp** (or the built-in `/whatsapp` web simulator).
- **Central Team (`superadmin` and `power` users):** Operate the **React Web MIS** (`web/`) to triage pickup requests, route them to partner agencies, monitor live trips, manage alerts, answer household queries, build campaigns/questionnaires, manage documents/masters/users/roles, and view reports and activity logs.
- **Agencies / Partners (`partner`):** Accept or deny routed requests, assign collectors, manage collectors, reset OTPs, and record/correct weights via a separate Flutter Android mobile app (`NOT IMPLEMENTED` in this workspace; backend APIs exist under `/api/partner/*`).
- **Waste Collectors (`collector`):** Acknowledge pickups, stream GPS trip coordinates, verify household OTPs, and record collected weights and photos via the Flutter mobile app (backend APIs exist under `/api/collector/*`).

All user-facing notifications in v3 use WhatsApp and in-app notifications; SMS sending was removed (historical `"sms"` notification rows are relabelled to `"whatsapp"` by `backend/app/upgrade.py`).

---

## 2. Technology Stack and Versions

### Frontend (`web/package.json`)
| Package / Tool | Version | Purpose |
|---|---|---|
| `react` | `18.3.1` | UI library |
| `react-dom` | `18.3.1` | DOM rendering (`createRoot`, `StrictMode`) |
| `react-router-dom` | `6.26.2` | Client-side routing (`BrowserRouter`, `Routes`, `Route`, `NavLink`, `Navigate`) |
| `vite` | `5.4.10` | Dev server, bundler, `/api` & `/uploads` proxy |
| `@vitejs/plugin-react` | `4.3.3` | React JSX transform |
| `echarts` | `5.5.1` | Analytics charts (`echarts/core`, CanvasRenderer, Bar/Line charts) |
| `leaflet` | `1.9.4` | Interactive maps (Dashboard zone map, Live map, Request trip map) |
| `protomaps-leaflet` | `5.1.0` | PMTiles vector basemap rendering in Leaflet |
| ESLint / Prettier / TypeScript / Test runner | `NOT IMPLEMENTED` | None configured in `web/package.json` |

### Backend (`backend/requirements.txt` & `backend/.venv/pyvenv.cfg`)
| Package / Tool | Version | Purpose |
|---|---|---|
| Python (`.venv`) | `3.11.9` | Backend runtime (`README.md` specifies Python 3.11) |
| `fastapi` | `0.115.6` | ASGI REST API framework |
| `uvicorn[standard]` | `0.32.1` | ASGI server |
| `SQLAlchemy` | `2.0.36` | ORM and database abstraction |
| `PyMySQL` | `1.1.1` | MySQL / MariaDB DBAPI driver |
| `python-multipart` | `0.0.19` | Multipart form/file upload parsing |
| `cryptography` | `44.0.0` | TLS/crypto dependency (required by PyMySQL/PyJWT) |
| `PyJWT` | `2.10.1` | HS256 JWT encoding/decoding |

### Routing Service (`routing/requirements.txt`)
| Package / Tool | Version | Purpose |
|---|---|---|
| Python | `3.12+` required (`routing/README.md`) | Required by `pyvalhalla` |
| `pyvalhalla` | `3.9.3` | Embedded Valhalla road routing engine |
| `fastapi` | `0.115.6` | Routing microservice HTTP API |
| `uvicorn` | `0.32.1` | ASGI server (port 8002) |
| `pmtiles` | unpinned | Cuts Bengaluru PMTiles extract from Protomaps builds |

### Database
- **Supported Engines:** SQLite (`backend/pride.db` fallback) and MySQL 8 / MariaDB (`mysql+pymysql://...`).
- **Workspace Node.js:** `v24.11.0` (observed in environment; `README.md` specifies Node 22).

---

## 3. Complete Folder Structure

*(Excludes `node_modules/`, `.venv/`, `__pycache__/`, and `.vite/`.)*

```text
pride-web-application/
├── .gitignore
├── README.md
├── wishlist1.md
├── backend/
│   ├── .env                         # Local env overrides (gitignored; values excluded)
│   ├── .jwt_secret                  # Auto-generated HS256 signing key (gitignored)
│   ├── migrate_sqlite_to_mysql.py   # Copies all tables/rows from SQLite to MySQL/MariaDB
│   ├── pride.db                     # Local SQLite database
│   ├── requirements.txt
│   ├── wa_inbound.log               # Logged inbound Indev WhatsApp gateway payloads
│   ├── wa_outbound.log              # Logged outbound Indev WhatsApp gateway requests/responses
│   ├── app/
│   │   ├── activity.py              # ActivityMiddleware & activity audit logger
│   │   ├── auth.py                  # JWT auth, session management, RBAC & /me endpoints
│   │   ├── bot.py                   # Multilingual WhatsApp chatbot state machine
│   │   ├── collector_api.py         # Collector mobile endpoints (/api/collector/*)
│   │   ├── db.py                    # .env loader, SQLAlchemy engine & SessionLocal
│   │   ├── i18n.py                  # English, Kannada, Hindi, Tamil copy & option mapping
│   │   ├── main.py                  # FastAPI entrypoint, MIS/partner/WA/document endpoints
│   │   ├── masters.py               # Zones, materials, partners, collectors, users, help, households
│   │   ├── models.py                # 39 SQLAlchemy ORM models / tables
│   │   ├── ops.py                   # Notifications, live map, roles, settings, activity log
│   │   ├── reports.py               # ECharts dataset reports, CSV exports, audit & notification logs
│   │   ├── routing.py               # Reverse proxy from /api/routing/* to routing service
│   │   ├── samples.py               # Additional sample campaigns, questions, documents
│   │   ├── seed.py                  # Schema creation + demo data seeder
│   │   ├── services.py              # Shared workflow logic (routing, OTP, trips, alerts, campaigns)
│   │   ├── testwhatsaap.py          # Legacy/duplicate copy of webhooks.py (not mounted)
│   │   ├── upgrade.py               # Additive column/table upgrader & --admin-only provisioner
│   │   ├── wa_gateway.py            # Indev WhatsApp Business gateway client & parser
│   │   ├── webhooks.py              # Meta Cloud API & Indev gateway webhook endpoints
│   │   └── whatsapp_date_flow.json  # WhatsApp Flow v6.2 CalendarPicker definition
│   ├── documents/                   # Uploaded document library files (gitignored)
│   ├── tests/
│   │   ├── book_pickups.py          # Script to book sample pickups via /api/wa/*
│   │   ├── collector_flow_test.py   # 42-check end-to-end role/collector/activity test
│   │   ├── endpoints_test.py        # 74-check JWT/masters/reports/webhook/DPDP test
│   │   └── flow_test.py             # End-to-end WhatsApp/campaign/document workflow test
│   └── uploads/                     # Uploaded profile & pickup photos (gitignored)
├── deploy/
│   ├── DEPLOY-V2.md                 # Server deployment runbook for istage v2
│   ├── deploy-istage-routing.sh     # Deploy & build Valhalla/PMTiles routing service
│   ├── deploy-istage-v2.sh          # Deploy v2 API (port 8011) + Web MIS
│   ├── deploy-istage.sh             # Legacy v1 deploy script (port 8010)
│   ├── htaccess                     # Legacy v1 Apache rewrite config
│   ├── htaccess-v2                  # Apache rewrite/proxy rules for /bbc-ma/pride/
│   ├── start-routing.sh             # Cron/daemon starter for routing service (:8002)
│   ├── start-v2.sh                  # Cron/daemon starter for v2 API (:8011)
│   └── start.sh                     # Legacy v1 API starter (:8010)
├── docs/
│   ├── api_catalogue.json           # Generated catalogue of endpoints
│   ├── api_catalogue.py             # Script to regenerate api_catalogue.json
│   ├── erd_a0.py                    # ReportLab A0 ERD generator (out of sync with 5 v3 tables)
│   ├── export_schema.py             # Script to export schema.json
│   ├── openapi.json                 # Exported OpenAPI spec
│   └── schema.json                  # Exported DB schema JSON
├── routing/
│   ├── README.md                    # Setup and API guide for Valhalla routing service
│   ├── build.sh                     # Downloads Karnataka OSM PBF and builds Valhalla tiles
│   ├── make_basemap.py              # Extracts Bengaluru PMTiles from Protomaps
│   ├── requirements.txt
│   └── service.py                   # Standalone FastAPI Valhalla & PMTiles server (:8002)
└── web/
    ├── index.html                   # SPA HTML entry ("PRIDE Central MIS")
    ├── package.json
    ├── package-lock.json
    ├── vite.config.js               # Vite config with BASE support & dev proxy
    ├── public/
    │   ├── downloads/.keep          # Target for Android APK downloads in production builds
    │   └── logos/                   # 4 organization logos (BBC Media Action, Hasiru Dala, etc.)
    └── src/
        ├── App.jsx                  # Root auth check, Shell layout, navigation menu, Account modal
        ├── api.js                   # Fetch wrapper, localStorage JWT storage, single-flight refresh
        ├── charts.jsx               # ECharts wrapper & palette
        ├── main.jsx                 # ReactDOM root + BrowserRouter
        ├── map.js                   # Basemap (PMTiles/OSM fallback) & /routing/route helper
        ├── styles.css               # Global CSS (design tokens, tables, modals, WhatsApp UI)
        ├── ui.jsx                   # Permissions helpers, date/kg formatters, usePoll, shared UI
        └── pages/
            ├── Activity.jsx         # Superadmin immutable activity log & CSV export
            ├── Alerts.jsx           # Operational alerts list & acknowledgement
            ├── Campaigns.jsx        # Campaign list, creation, per-person planning & launch
            ├── Dashboard.jsx        # KPIs, ZoneMap, sparkline, turnaround/material bars, events
            ├── Demo.jsx             # Standalone WhatsApp simulator (/whatsapp)
            ├── Documents.jsx        # Versioned document library (draft/published/deleted)
            ├── Households.jsx       # Household directory, profile, persona, DPDP erase, chat
            ├── LiveMap.jsx          # Real-time collector trip map & open pickup board
            ├── Login.jsx            # Web MIS sign-in page
            ├── Partners.jsx         # Agencies grid, detail, collector management
            ├── Personalised.jsx     # Persona-based ad-hoc questionnaire preview/send/history
            ├── Queries.jsx          # Household free-text queries & WhatsApp reply interface
            ├── Questionnaires.jsx   # Tabs: Personalised, Sets, Responses, Question Bank, Festivals
            ├── Reports.jsx          # Lazy-loaded ECharts reports & CSV downloads
            ├── RequestDetail.jsx    # Routing, collector progress, OTP resend, trip map, corrections
            ├── Requests.jsx         # Pickup request table with status/zone/text filtering
            ├── Responses.jsx        # Survey response charts split by gender/age
            ├── SetEditor.jsx        # Create/edit team-built question sets
            └── Settings.jsx         # Tabbed admin: Zones, Materials, Help, Users, Roles, System, Messages
```

---

## 4. Frontend Architecture

### Entry & Build Configuration
- **`web/src/main.jsx`:** Mounts `<App />` inside `<React.StrictMode>` and `<BrowserRouter basename={import.meta.env.BASE_URL.replace(/\/$/, "")}>`. Imports `leaflet/dist/leaflet.css` and `./styles.css`.
- **`web/vite.config.js`:**
  - `base`: `process.env.BASE || "/"` (supports subfolder deployment such as `/bbc-ma/pride/`).
  - `server.port`: `5173`.
  - `server.proxy`: Proxies `/api` and `/uploads` to `http://127.0.0.1:8000`.

### Routing (`web/src/App.jsx`)
- **Top-level routes:**
  - `/whatsapp` → `<WhatsAppPage />` (no authentication required; phone simulator).
  - `/login` → `<Login onLogin={setUser} />` (redirects to `/` if authenticated).
  - `/*` → `<Shell user={user} onLogout={...} />` if authenticated, else redirects to `/login`.
- **Authenticated `<Shell />` routes:**
  - Role check: Only `superadmin` and `power` are allowed into the MIS shell. If `partner` or `collector` logs in and reaches `<Shell />`, a static card instructs them to use the Android mobile app.
  - Inline permission guard: `guard(module, element)` evaluates `can(module)` (or `can(anyModule)` for Settings array) and redirects unauthorized users to `home` (first visible menu route or `/partners`).
  - **Routes:** `/`, `/live`, `/requests`, `/requests/:id`, `/alerts`, `/queries`, `/partners`, `/partners/:id`, `/households`, `/households/:id`, `/questionnaires`, `/questionnaires/sets/:id`, `/campaigns`, `/campaigns/:id`, `/documents`, `/reports` (wrapped in `React.lazy` + `<Suspense>`), `/activity`, `/settings`, `/settings/:tab`, `*` (redirect to `home`).
  - Note: `/partners` and `/partners/:id` have `m = null` in the menu and are not wrapped in `guard()`, so any authenticated web role can view them.

### Components & Shared Modules
- **`web/src/ui.jsx`:**
  - Constants: `STATUS` (9 step labels) and `ROLE` (4 role display names).
  - Global permissions store: `let perms = {}`, `setPermissions(user)`, `can(module, level = "view")`.
  - Formatters: `fmtWhen`, `fmtDate`, `ago`, `kg`.
  - `usePoll(fn, ms, deps)`: Custom hook that executes `fn()` immediately, whenever `deps` change, and on `setInterval(load, ms)` when `ms > 0`. Returns `[data, reload, error]`.
  - UI components: `Logos`, `RightLogos`, `Card`, `Pill`, `StatusPills`, `Kpi`, `Modal`, `Bars`, `Score`.
- **`web/src/charts.jsx`:** Registers `BarChart`, `LineChart`, `DatasetComponent`, `GridComponent`, `LegendComponent`, `TooltipComponent`, and `CanvasRenderer` from `echarts/core`. Provides `base()` option builder and `<Chart />` component with `ResizeObserver`.
- **`web/src/map.js`:** Provides `addBasemap(map)` (probes `/api/routing/basemap/bengaluru.pmtiles` with `Range: bytes=0-126`; uses `protomaps-leaflet` if available, else falls back to `tile.openstreetmap.org`), `roadRoute(a, b, mode)`, `dot()`, `km()`, `mins()`.

### State Management & API Usage
- **No external state library** (no Redux, Zustand, React Query, or React Context for auth).
- Root `App` holds `user` and `checked` via `useState`. On mount, if `localStorage` has `pride_mis_token`, it calls `GET /api/me`.
- `<Shell />` calls `setPermissions(user)` directly during render and polls `/api/stats?days=30` (15s) and `/api/me` (60s) to refresh permissions live.
- Logout and dropdown coordination use browser `window` custom events (`pride:logout` and `pride:menu`).
- API calls are performed directly inside page components using `api()`, `upload()`, `openFile()`, and `uploadsUrl()` from `web/src/api.js`.

---

## 5. Backend Architecture

**Entrypoint:** `backend/app/main.py`
1. Calls `ensure_columns()` from `upgrade.py` at module import time (creates missing tables, applies `NEW_COLUMNS`, drops `OLD_TABLES`).
2. Creates `FastAPI(title="PRIDE API", version="0.3", docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")`.
3. Attaches `A.ActivityMiddleware` (captures IP via `X-Forwarded-For` when peer is localhost, User-Agent, authenticated user via `ContextVar`, and auto-logs unhandled `POST/PUT/PATCH/DELETE` 2xx mutations).
4. Attaches `CORSMiddleware(allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])`.
5. Mounts static `/uploads` (`backend/uploads/`).
6. Includes routers:
   - `auth_router` (`backend/app/auth.py`)
   - `masters_router` (`backend/app/masters.py`)
   - `reports_router` (`backend/app/reports.py`)
   - `webhooks_router` (`backend/app/webhooks.py`)
   - `routing_router` (`backend/app/routing.py`)
   - `collector_router` (`backend/app/collector_api.py`)
   - `ops_router` (`backend/app/ops.py`)
7. Applies OpenAPI route tags via `TAGS` prefix mapping and mounts `web/dist/assets` + catch-all SPA fallback `/{path:path}` if `web/dist` exists.

### Module Breakdown
- **`db.py`:** Parses `backend/.env` (`os.environ.setdefault`), sets `DATABASE_URL` (defaulting to `sqlite:///backend/pride.db`), configures SQLAlchemy engine (`pool_pre_ping=True`, `READ COMMITTED` for MySQL/MariaDB, `check_same_thread=False` for SQLite), and provides `get_db()`.
- **`services.py`:** Shared domain rules: password hashing (`hash_password`), IMD seasons (`season_of`), phone masking (`mask_phone`), Haversine distance (`metres`), request routing/denial/assignment, OTP generation/hashing/verification, trip & GPS point accumulation, late/no-ack/stalled/far/low-rating alert generation (`refresh_late_alerts`), questionnaire eligibility & personalization (`personal_pick`), campaign planning/launching (`plan_campaign`, `launch_campaign`), and coordinate jitter seeding (`fill_coordinates`).
- **`bot.py` & `i18n.py`:** Deterministic state machine (`STEPS`) handling WhatsApp onboarding, DPDP guardian consent, pickup booking, tracking, keyword FAQs, free-text query creation, questionnaire answering, and post-collection 1–5 ratings across English, Kannada, Hindi, and Tamil.
- **`wa_gateway.py`:** Outbound Indev WhatsApp gateway HTTP client (`urllib.request`) supporting interactive reply buttons (1–3 options), interactive lists (4–10 options), WhatsApp Calendar Flows (`whatsapp_date_flow.json`), and plain numbered text fallback, plus inbound Cloud API JSON parser with in-memory message ID deduplication (`_seen`, max 500 entries).
- **`testwhatsaap.py`:** Older/unmounted copy of `webhooks.py` (contains `verify` and `incoming` without `gateway_incoming` or `nfm_reply` Flow handling). Not imported by `main.py`.

---

## 6. Database Architecture

**ORM:** SQLAlchemy 2.0 (`DeclarativeBase` in `backend/app/models.py`), configured for both SQLite and MySQL 8 / MariaDB (`Float(53)` / `DOUBLE` for coordinates, explicit `String` lengths, `READ COMMITTED` isolation on MySQL/MariaDB).

### Complete Table Inventory (39 Tables)

| Group | Table | Key Columns & Relationships |
|---|---|---|
| **Reference** | `zone` | `id`, `no` (unique), `code` (unique), `name`, `lat`, `lng` |
| | `material` | `id`, `code` (unique), `name`, `paid` (bool), `rate_per_kg` |
| | `partner_zone` | Association table (`partner_id`, `zone_id`) |
| | `partner_material` | Association table (`partner_id`, `material_id`) |
| **People & Auth** | `partner` | `id`, `code` (unique), `name`, `kind`, `phone`, `address`, `lat`, `lng`, `active`; M2M `zones`, `materials` |
| | `app_user` | `id`, `username` (unique, 40), `password_hash` (128), `name`, `role` (`superadmin`/`power`/`partner`/`collector`), `partner_id` (FK), `collector_id` (FK), `photo`, `last_seen_at`, `phone`, `address`, `language`, `active` |
| | `auth_session` | `id`, `jti` (unique, 36), `user_id` (FK `app_user.id`), `client` (`mis`/`app`), `issued_at`, `expires_at`, `revoked_at`, `device` |
| | `login_event` | `id`, `user_id` (FK), `at`, `lat`, `lng`, `device` |
| | `collector` | `id`, `code` (unique), `partner_id` (FK), `name`, `phone`, `address`, `lat`, `lng`, `zone_id` (FK), `zone2_id` (FK), `id_verified`, `kit_issued`, `active`, `joined_on` |
| | `household` | `id`, `code` (unique), `phone` (unique), `name`, `language`, `age_band`, `gender`, `address`, `lat`, `lng`, `zone_id` (FK), `dwelling`, `consent_service_at`, `consent_questions_at`, `guardian_consent_at`, `questions_opted_out`, `created_at`, `last_seen_at`, `chat_state`, `chat_data` |
| **Messaging** | `message` | `id`, `household_id` (FK), `direction` (`in`/`out`), `body` (Text), `options` (JSON Text), `kind` (`text`/`photo`/`template`/`otp`), `created_at` |
| **Pickup Service** | `pickup_request` | `id`, `code` (unique), `household_id` (FK), `zone_id` (FK), `address`, `lat`, `lng`, `est_kg`, `preferred_at`, `note`, `has_photo`, `status` (`new`/`with_partner`/`assigned`/`collected`/`rated`/`cancelled`), `stage` (`assigned`/`acknowledged`/`on_the_way`/`arrived`), `acknowledged_at`, `started_at`, `arrived_at`, `otp_hash`, `otp_sent_at`, `otp_tries`, `otp_locked`, `otp_ok_at`, `collected_lat`, `collected_lng`, `recorded_by`, `partner_id` (FK), `collector_id` (FK), `scheduled_at`, `created_at`, `routed_at`, `assigned_at`, `collected_at`, `total_kg`, `pickup_photo`, `cancel_reason` |
| | `request_item` | `id`, `request_id` (FK `pickup_request.id`), `material_id` (FK `material.id`) |
| | `routing` | `id`, `request_id` (FK), `partner_id` (FK), `routed_by` (FK `app_user.id`), `routed_at`, `response` (`pending`/`accepted`/`denied`/`withdrawn`), `reason`, `responded_at` |
| | `assignment` | `id`, `request_id` (FK), `collector_id` (FK), `assigned_by` (FK `app_user.id`), `scheduled_at`, `comment`, `created_at` |
| | `pickup_item` | `id`, `request_id` (FK), `material_id` (FK), `kg` |
| | `rating` | `id`, `request_id` (FK, unique), `collector_id` (FK), `punctuality`, `behaviour`, `created_at` |
| | `notification` | `id`, `request_id` (FK, nullable), `channel` (`whatsapp`/`app`), `recipient_type`, `recipient`, `body`, `status`, `created_at`, `user_id` (FK, nullable), `title`, `read_at` |
| | `alert` | `id`, `kind` (`denied`/`late`/`low_rating`/`no_ack`/`otp`/`stalled`/`far`), `request_id` (FK), `partner_id` (FK), `message`, `created_at`, `acknowledged_at`; UniqueConstraint `(kind, request_id)` |
| | `event` | `id`, `request_id` (FK, nullable), `at`, `actor`, `text` |
| **Trips** | `trip` | `id`, `request_id` (FK), `collector_id` (FK), `mode` (`scooter`/`foot`), `started_at`, `arrived_at`, `ended_at`, `start_lat`, `start_lng`, `planned_m`, `planned_s`, `travelled_m`, `last_lat`, `last_lng`, `last_at` |
| | `trip_point` | `id`, `trip_id` (FK `trip.id`), `at`, `lat`, `lng`, `accuracy` |
| **Questionnaires & Campaigns** | `festival` | `id`, `name`, `starts_on`, `ends_on` |
| | `question` | `id`, `text`, `options` (JSON), `trait`, `gender`, `age_bands`, `season`, `festival_id` (FK), `active`, `section`, `translations` (JSON) |
| | `question_set` | `id`, `name`, `gender`, `age_bands`, `season`, `festival_id` (FK), `needs_question_id` (FK), `needs_answer`, `gap_days`, `status` (`draft`/`active`), `kind` (`fixed`/`personal`/`campaign`), `household_id` (FK), `campaign_id` (FK), `created_at` |
| | `set_question` | `id`, `set_id` (FK), `question_id` (FK), `position`, `why` |
| | `campaign` | `id`, `name`, `season`, `festival_id` (FK), `starts_on`, `ends_on`, `max_questions`, `gap_days`, `status` (`draft`/`planned`/`launched`), `created_by`, `created_at`, `launched_at` |
| | `questionnaire_send` | `id`, `set_id` (FK), `household_id` (FK), `sent_at`, `status` (`queued`/`asking`/`completed`), `position` |
| | `answer` | `id`, `send_id` (FK), `household_id` (FK), `question_id` (FK), `answer`, `answered_at` |
| | `persona_trait` | `id`, `household_id` (FK), `trait`, `value`, `source`, `updated_at`; UniqueConstraint `(household_id, trait)` |
| **Queries** | `query` | `id`, `code` (unique), `household_id` (FK), `text`, `topic`, `status` (`open`/`answered`/`closed`), `created_at`, `answered_at`, `closed_at` |
| | `query_reply` | `id`, `query_id` (FK), `author`, `from_household`, `body`, `created_at` |
| **Documents & Help** | `document` | `id`, `title`, `description`, `status` (`draft`/`published`), `filename`, `mime`, `size`, `sha256`, `stored_name`, `version`, `created_by`, `created_at`, `updated_at`, `published_at`, `deleted_at` |
| | `document_version` | `id`, `document_id` (FK), `version`, `filename`, `mime`, `size`, `sha256`, `stored_name`, `uploaded_by`, `uploaded_at` |
| | `document_event` | `id`, `document_id` (FK), `at`, `actor`, `action` |
| | `help_article` | `id`, `title`, `points` (JSON list) |
| **Admin & Audit** | `role_permission` | `id`, `role`, `module`, `level` (`none`/`view`/`edit`); UniqueConstraint `(role, module)` |
| | `app_setting` | `name` (PK), `value` |
| | `activity` | `id`, `at`, `user_id` (FK, nullable), `username`, `name`, `role`, `app`, `ip`, `agent`, `kind`, `detail`, `request_id` (FK, nullable) |

### Schema Migrations & Data Scripts
- **No Alembic** (`NOT IMPLEMENTED`). Schema updates are handled imperatively in `backend/app/upgrade.py`:
  - `ensure_columns()` runs `Base.metadata.create_all(engine)`, inspects existing columns, runs `ALTER TABLE ... ADD COLUMN ...` for items in `NEW_COLUMNS`, and drops `auth_token` if present.
  - `upgrade()` runs `ensure_columns()`, `add_samples(db)`, `add_roles(db)`, and `S.fill_coordinates(db)`.
  - `ensure_admin()` (invoked exclusively via `python -m app.upgrade --admin-only`) provisions an initial `superadmin` from `INITIAL_ADMIN_*` environment variables without running `ensure_columns()` or `upgrade()`, and aborts if any `superadmin` or conflicting username exists.
- **`backend/migrate_sqlite_to_mysql.py`:** Standalone CLI script (`--source`, `--dest`, `--force`, `--batch`) that creates schema via `Base.metadata.create_all(dst)`, disables `FOREIGN_KEY_CHECKS` on MySQL/MariaDB, copies all rows across all `Base.metadata.sorted_tables`, and verifies row-count parity.

---

## 7. Complete API Catalogue

All backend routes are mounted under `/api` (plus static `/uploads` and SPA fallback).
- **Auth Legend:** `Open` (no JWT), `Signed-in` (`current_user` / `current_session`), `Admin(<module>)` (web role `superadmin` or `power` with `view` on GET / `edit` on mutating requests), `Superadmin` (`role == "superadmin"`), `Partner` (`role == "partner"`), `Collector` (`role == "collector"`).

### 7.1 Sign-in, Profile & Notifications (`auth.py`, `ops.py`)
| Method | Endpoint | Auth | Purpose | Request | Response |
|---|---|---|---|---|---|
| `POST` | `/api/login` | Open | Sign in; issues JWTs & session | `{username, password, lat?, lng?, device?, client?}` | `{token, access_token, refresh_token, token_type, expires_in, user}` |
| `POST` | `/api/auth/refresh` | Open (Refresh JWT) | Rotate/re-issue access token | `{refresh_token}` | `{token, access_token, refresh_token, token_type, expires_in}` |
| `POST` | `/api/auth/logout` | Signed-in | Revoke current `AuthSession` | — | `{ok: true}` |
| `GET` | `/api/auth/sessions` | Signed-in | List my active sessions | — | `[{jti, client, device, issued_at, expires_at, revoked_at, current}]` |
| `GET` | `/api/me` | Signed-in | Current user profile & web permissions | — | `{id, username, name, role, role_name, phone, address, language, active, photo, last_seen_at, partner, collector, permissions?}` |
| `PATCH` | `/api/me` | Signed-in | Update name, address, language | `{name, address?, language?}` | `user_out` |
| `POST` | `/api/me/photo` | Signed-in | Upload profile photo (<=5 MB) | Multipart `file` | `user_out` |
| `POST` | `/api/me/password` | Signed-in | Change own password; revokes other sessions | `{current, new}` | `{ok: true}` |
| `GET` | `/api/me/notifications` | Signed-in | Fetch app notifications | Query: `after?`, `limit?` | `{unread, rows: [{id, title, body, request_id, code, at, read}], latest}` |
| `POST` | `/api/me/notifications/read` | Signed-in | Mark app notifications read | `{ids?: int[]}` | `{ok: true}` |

### 7.2 Reference Data & Health (`main.py`)
| Method | Endpoint | Auth | Purpose | Request | Response |
|---|---|---|---|---|---|
| `GET` | `/api/meta` | Open | Reference lists & metadata | — | `{zones, materials, partners, seasons, season_now, age_bands, genders, languages, sections, edit_days, partner_kinds, deny_reasons}` |
| `GET` | `/api/help` | Open | Mobile app help articles | — | `[{id, title, points: string[]}]` |
| `GET` | `/api/health` | Open | API health check | — | `{ok: true, time}` |

### 7.3 Dashboard, Requests, Alerts & Live Map (`main.py`, `ops.py`)
| Method | Endpoint | Auth | Purpose | Request | Response |
|---|---|---|---|---|---|
| `GET` | `/api/stats` | `Admin(dashboard)` | Dashboard KPIs & zone breakdown | Query: `days?=30`, `zone?` | `{days, requests, pending, new, collected, kg, late, on_time_pct, buckets, by_zone, by_material, punctuality, behaviour, excellent_pct, households, messages, trend, stages, alerts, queries_open}` |
| `GET` | `/api/events` | `Admin(dashboard)` | Recent request timeline events | Query: `limit?=15` | `[{at, actor, text, request_id, code}]` |
| `GET` | `/api/requests` | `Admin(requests)` | List requests (up to 300) | Query: `status?`, `zone?`, `partner?`, `q?` | `request_out[]` |
| `GET` | `/api/requests/{rid}` | `Admin(requests)` | Request detail + partner options | — | `request_detail` + `partner_options[]` |
| `POST` | `/api/requests/{rid}/route` | `Admin(requests)` | Route/reassign request to partner | `{partner_id}` | `request_detail` |
| `POST` | `/api/requests/{rid}/cancel` | `Admin(requests)` | Cancel request & notify household | `{reason}` | `request_detail` |
| `POST` | `/api/requests/{rid}/otp` | `Admin(requests)` | Resend new OTP to household | — | `request_detail` |
| `PUT` | `/api/requests/{rid}/collected` | `Admin(requests)` | Correct collected weights (<=7 days) | `{items: [{material_id, kg}]}` | `request_detail` |
| `GET` | `/api/alerts` | `Admin(alerts)` | List open or all alerts (refreshes late) | Query: `all?=false` | `[{id, kind, message, created_at, acknowledged_at, request_id, request_status}]` |
| `POST` | `/api/alerts/{aid}/ack` | `Admin(alerts)` | Acknowledge an alert | — | `{ok: true}` |
| `GET` | `/api/live` | `Admin(map)` | Active collector trips & open board | Query: `zone?`, `partner?` | `{at, trips, board, counts, refresh_seconds}` |

### 7.4 Partners, Collectors, Households & Queries (`main.py`, `masters.py`)
| Method | Endpoint | Auth | Purpose | Request | Response |
|---|---|---|---|---|---|
| `GET` | `/api/partners` | `Admin(masters)` *(open read)* | List partners with metrics | — | `partner_out[]` |
| `GET` | `/api/partners/{pid}` | `Admin(masters)` *(open read)* | Partner detail, collectors, denials | — | `partner_out` + `{collector_list, coordinators, denials}` |
| `POST` | `/api/partners` | `Admin(masters)` | Create partner | `{name, kind, phone, address, zone_ids, material_ids, active?}` | `partner_out` |
| `PUT` | `/api/partners/{pid}` | `Admin(masters)` | Edit partner / toggle active | `{name, kind, phone, address, zone_ids, material_ids, active}` | `partner_out` |
| `GET` | `/api/collectors` | `Admin(masters)` *(open read)* | List collectors with stats | Query: `partner?` | `collector_stats[]` |
| `POST` | `/api/collectors` | `Admin(masters)` | Register collector + create login | `{partner_id, name, phone, address, zone_id, zone2_id?, id_verified?, kit_issued?, active?}` | `collector_stats` |
| `PUT` | `/api/collectors/{cid}` | `Admin(masters)` | Update collector & sync login | `{name, phone, address, zone_id, zone2_id?, id_verified?, kit_issued?, active?}` | `collector_stats` |
| `GET` | `/api/households` | `Admin(households)` | Searchable households (masked phone) | Query: `q?` | `[{id, code, name, phone, language, age_band, gender, zone, requests, answers, questions_ok, since}]` |
| `GET` | `/api/households/{hid}` | `Admin(households)` | Household detail, persona, history | — | `{..., persona, requests, answers, sends, queries, guardian_consent_at, campaigns}` |
| `PUT` | `/api/households/{hid}` | `Admin(households)` | Edit household profile / opt-out | `{name, address, zone_id, language, age_band, gender, dwelling, questions_opted_out}` | `{ok, id, code}` |
| `GET` | `/api/households/{hid}/messages` | `Admin(households)` | WhatsApp chat history (OTPs masked) | Query: `limit?=200` | `[{id, direction, body, kind, at}]` |
| `POST` | `/api/households/{hid}/erase` | `Admin(households)` | DPDP personal data erasure | `{confirm: "<HH-CODE>"}` | `{ok: true}` |
| `GET` | `/api/queries` | `Admin(households)` | List household free-text queries | Query: `status?=open` | `{rows, counts}` |
| `GET` | `/api/queries/{qid}` | `Admin(households)` | Query detail + replies + persona | — | `query_out` + `{recent_requests, persona}` |
| `POST` | `/api/queries/{qid}/reply` | `Admin(households)` | Send WhatsApp reply to query | `{text, close?}` | `query_detail` |
| `POST` | `/api/queries/{qid}/close` | `Admin(households)` | Close query without replying | — | `query_detail` |
| `GET` | `/api/faqs` | `Admin(households)` | Approved English FAQ snippets | — | `[{title, text}]` |

### 7.5 Questionnaires, Festivals, Campaigns & Responses (`main.py`)
| Method | Endpoint | Auth | Purpose | Request | Response |
|---|---|---|---|---|---|
| `GET` | `/api/questions` | `Admin(questions)` | Question bank list | — | `[{id, text, options, trait, gender, age_bands, season, festival_id, festival, active, section, translations, answers, in_sets}]` |
| `POST` | `/api/questions` | `Admin(questions)` | Create question | `QuestionIn` | `question_out` |
| `PUT` | `/api/questions/{qid}` | `Admin(questions)` | Edit/pause question | `QuestionIn` | `question_out` |
| `GET` | `/api/sets` | `Admin(questions)` | Team-built (`fixed`) question sets | — | `set_out[]` |
| `POST` | `/api/sets` | `Admin(questions)` | Create question set | `SetIn` | `set_out` |
| `PUT` | `/api/sets/{sid}` | `Admin(questions)` | Edit question set | `SetIn` | `set_out` |
| `GET` | `/api/sets/{sid}/preview` | `Admin(questions)` | Eligible household count & skips | — | `{eligible, names, skipped}` |
| `POST` | `/api/sets/{sid}/send` | `Admin(questions)` | Send set to eligible households | — | `{sent, households, skipped}` |
| `GET` | `/api/festivals` | Open | List festival calendar | — | `[{id, name, starts_on, ends_on, on_now}]` |
| `POST` | `/api/festivals` | `Admin(questions)` | Add festival | `{name, starts_on, ends_on}` | `festivals[]` |
| `DELETE` | `/api/festivals/{fid}` | `Admin(questions)` | Delete unused festival | — | `festivals[]` |
| `GET` | `/api/personal/preview` | `Admin(questions)` | Preview personalized picks | Query: `gap_days?=14`, `max_q?=3`, `household_id?` | `{season, festival, eligible, rows, skipped}` |
| `POST` | `/api/personal/send` | `Admin(questions)` | Send personalized sets | `{gap_days?=14, max_q?=3, household_ids?}` | `{sent, households, skipped}` |
| `GET` | `/api/personal/history` | `Admin(questions)` | Last 100 personal sends | — | `[{household, sent_at, status, questions, answers}]` |
| `GET` | `/api/responses` | `Admin(responses)` | Aggregated & recent answers | Query: `question_id?`, `gender?`, `age_band?`, `season?`, `kind?` | `{total, households, questions, answers}` |
| `GET` | `/api/campaigns` | `Admin(questions)` | List campaigns | — | `campaign_out[]` |
| `POST` | `/api/campaigns` | `Admin(questions)` | Create & plan campaign | `{name, season?, festival_id?, starts_on, ends_on, max_questions?, gap_days?}` | `campaign_out(full=True)` |
| `GET` | `/api/campaigns/{cid}` | `Admin(questions)` | Campaign plan, stats & `left_out` | — | `campaign_out(full=True)` |
| `PUT` | `/api/campaigns/{cid}` | `Admin(questions)` | Edit draft/planned campaign & replan | `CampaignIn` | `campaign_out(full=True)` |
| `POST` | `/api/campaigns/{cid}/plan` | `Admin(questions)` | Rebuild household sequences | — | `campaign_out(full=True)` |
| `POST` | `/api/campaigns/{cid}/launch` | `Admin(questions)` | Launch campaign via WhatsApp | — | `campaign_out(full=True)` + `{sent}` |
| `DELETE` | `/api/campaigns/{cid}/people/{sid}` | `Admin(questions)` | Exclude household from campaign | — | `campaign_out(full=True)` |
| `DELETE` | `/api/campaigns/{cid}/people/{sid}/questions/{qid}` | `Admin(questions)` | Remove question from sequence | — | `campaign_out(full=True)` |
| `POST` | `/api/campaigns/{cid}/people/{sid}/questions/{qid}/swap` | `Admin(questions)` | Swap question for next match | — | `campaign_out(full=True)` |

### 7.6 Document Library (`main.py`)
| Method | Endpoint | Auth | Purpose | Request | Response |
|---|---|---|---|---|---|
| `GET` | `/api/documents` | `Admin(documents)` | List documents & counts | Query: `status?`, `deleted?=false` | `{rows: doc_out[], counts: {draft, published, deleted}}` |
| `POST` | `/api/documents` | `Admin(documents)` | Upload new document (<=25 MB) | Multipart: `title`, `description?`, `status?`, `file` | `doc_out(full=True)` |
| `GET` | `/api/documents/ai-ready` | `Admin(documents)` | List published undeleted docs | — | `[{id, title, version, sha256, mime, updated_at}]` |
| `GET` | `/api/documents/{did}` | `Admin(documents)` | Document detail, versions, history, duplicates | — | `doc_out(full=True)` |
| `PUT` | `/api/documents/{did}` | `Admin(documents)` | Edit title & description | `{title, description?}` | `doc_out(full=True)` |
| `POST` | `/api/documents/{did}/file` | `Admin(documents)` | Upload new version of file | Multipart `file` | `doc_out(full=True)` |
| `POST` | `/api/documents/{did}/status` | `Admin(documents)` | Publish or move to draft | `{status: "published" \| "draft"}` | `doc_out(full=True)` |
| `DELETE` | `/api/documents/{did}` | `Admin(documents)` | Soft-delete document | — | `{ok: true}` |
| `POST` | `/api/documents/{did}/restore` | `Admin(documents)` | Restore soft-deleted document | — | `doc_out(full=True)` |
| `GET` | `/api/documents/{did}/download` | `Admin(documents)` | Download current or specific version | Query: `version?` | Binary `FileResponse` (`X-Content-Type-Options: nosniff`) |

### 7.7 Masters, Users, Roles, Settings, Reports & Logs (`masters.py`, `ops.py`, `reports.py`)
| Method | Endpoint | Auth | Purpose | Request | Response |
|---|---|---|---|---|---|
| `GET/POST/PUT` | `/api/zones`, `/api/zones/{zid}` | `Admin(masters)` *(GET open read)* | List/add/edit Bengaluru zones | `{name, code?, lat, lng}` | `zone_out` / `zone_out[]` |
| `GET/POST/PUT` | `/api/materials`, `/api/materials/{mid}` | `Admin(masters)` *(GET open read)* | List/add/edit materials & rates | `{name, paid?, rate_per_kg?}` | `material_out` / `material_out[]` |
| `POST/PUT/DELETE` | `/api/help`, `/api/help/{hid}` | `Admin(masters)` | Create/edit/delete help articles | `{title, points: string[]}` | `help_out` / `{ok: true}` |
| `GET` | `/api/users` | `Admin(users)` | List all users + last sign-in | — | `user_out[]` + `last_sign_in` |
| `GET` | `/api/users/{uid}` | `Admin(users)` | User detail + open sessions + logins | — | `user_out` + `{sessions, sign_ins}` |
| `POST` | `/api/users` | `Admin(users)` | Create user account | `UserNew` | `user_out` |
| `PUT` | `/api/users/{uid}` | `Admin(users)` | Edit user / deactivate (revokes sessions) | `UserEdit` | `user_out` |
| `POST` | `/api/users/{uid}/password` | `Admin(users)` | Reset user password & revoke all sessions | `{password}` | `{ok: true}` |
| `POST` | `/api/users/{uid}/sign-out` | `Admin(users)` | Revoke all active sessions for user | — | `{ok: true}` |
| `GET` | `/api/roles` | `Superadmin` | Roles summary & power permissions | — | `{modules, roles, levels, permissions, defaults, mobile}` |
| `PUT` | `/api/roles/power` | `Superadmin` | Update power user module levels | `{[module]: "none" \| "view" \| "edit"}` | `roles_out` |
| `GET` | `/api/settings` | `Admin(settings)` | List 7 operational settings | — | `[{name, label, value, default, min, max}]` |
| `PUT` | `/api/settings` | `Admin(settings)` | Update operational settings | `{[name]: int}` | `settings_out` |
| `GET` | `/api/activity` | `Superadmin` | Paginated immutable activity log | Query: `date_from?`, `date_to?`, `user?`, `app?`, `kind?`, `q?`, `request_id?`, `page?`, `size?` | `{total, page, size, rows, by_kind, all, kinds, apps, users}` |
| `GET` | `/api/activity.csv` | `Superadmin` | Export filtered activity log (<=20k rows) | Same filter query params | CSV stream (logged as `Export`) |
| `GET` | `/api/reports/{name}` | `Admin(reports)` or `Partner` (subset) | ECharts dataset (`requests`, `materials`, `partners`, `collectors`, `zones`, `turnaround`, `ratings`, `engagement`) | Query: `from?`, `to?`, `zone?`, `partner?`, `group?=day`, `measure?` | `{title, from, to, group, zone, partner, dimensions, source, note?}` |
| `GET` | `/api/exports/{name}.csv` | `Admin(reports)` | Download CSV (`requests`, `weights`, `households`, `answers`, `queries`, `collectors`, `partners`) | Same window query params | CSV stream |
| `GET` | `/api/audit` | `Superadmin` | Event audit trail | Query: `from?`, `to?`, `q?`, `actor?`, `request_id?`, `page?`, `size?` | `{total, page, size, rows}` |
| `GET` | `/api/notifications` | `Admin(whatsapp)` | Outbound WhatsApp & app message log | Query: `from?`, `to?`, `channel?`, `status?`, `request_id?`, `page?`, `size?` | `{total, page, size, rows}` |

### 7.8 Partner App (`main.py`, `masters.py`) & Collector App (`collector_api.py`)
| Method | Endpoint | Auth | Purpose | Request / Notes |
|---|---|---|---|---|
| `GET` | `/api/partner/summary` | `Partner` | Agency KPIs and rating averages | — |
| `GET` | `/api/partner/requests` | `Partner` | Agency requests (`scope`: `open`/`new`/`assigned`/`done`, `q?`) | Full household phone |
| `GET` | `/api/partner/requests/{rid}` | `Partner` | Request detail + ranked `collector_options` | — |
| `POST` | `/api/partner/requests/{rid}/deny` | `Partner` | Deny routed request -> returns to `new`, raises alert | `{reason}` |
| `POST` | `/api/partner/requests/{rid}/assign` | `Partner` | Assign collector & scheduled time | `{collector_id, scheduled_at, comment?}` |
| `POST` | `/api/partner/requests/{rid}/collected` | `Partner` | Agency marks collected without OTP | `{items: [{material_id, kg}]}` |
| `PUT` | `/api/partner/requests/{rid}/collected` | `Partner` | Correct weights within 7 days | `{items: [{material_id, kg}]}` |
| `POST` | `/api/partner/requests/{rid}/otp` | `Partner` | Send new OTP to household | — |
| `POST` | `/api/partner/requests/{rid}/photo` | `Partner` | Upload pickup photo (<=10 MB) | Multipart `file` |
| `POST` | `/api/partner/requests/{rid}/missed` | `Partner` | Mark collector visit missed; reset to `with_partner` | `{reason}` |
| `GET/POST` | `/api/partner/collectors` | `Partner` | List or register collector + app login | `CollectorIn` |
| `GET/PUT` | `/api/partner/collectors/{cid}` | `Partner` | Collector detail/history or edit/deactivate | `CollectorEdit` |
| `POST` | `/api/partner/collectors/{cid}/password` | `Partner` | Reset collector password & revoke sessions | `{password}` |
| `GET` | `/api/collector/summary` | `Collector` | Collector counts, ratings, `track_seconds`, `otp_digits` | — |
| `GET` | `/api/collector/pickups` | `Collector` | List pickups (`scope`: `new`/`open`/`done`) | Masks address/phone before ack |
| `GET` | `/api/collector/pickups/{rid}` | `Collector` | Single pickup + open trip | — |
| `POST` | `/api/collector/pickups/{rid}/acknowledge` | `Collector` | Accept pickup -> generates & sends OTP to household | — |
| `POST` | `/api/collector/pickups/{rid}/decline` | `Collector` | Decline pickup -> returns to `with_partner` | `{reason}` |
| `POST` | `/api/collector/pickups/{rid}/start` | `Collector` | Start trip -> creates `Trip`, notifies household | `{lat?, lng?, mode?, planned_m?, planned_s?}` |
| `POST` | `/api/collector/pickups/{rid}/location` | `Collector` | Stream GPS point(s) (up to 200 offline points) | `{points?, lat?, lng?, accuracy?}` |
| `POST` | `/api/collector/pickups/{rid}/arrived` | `Collector` | Mark arrived at door | `{lat?, lng?}` |
| `POST` | `/api/collector/pickups/{rid}/otp` | `Collector` | Verify household OTP (locks after `otp_tries`) | `{code}` -> `{ok, locked?, left?}` |
| `POST` | `/api/collector/pickups/{rid}/collected` | `Collector` | Record collected weights (requires `otp_ok_at`) | `{items: [{material_id, kg}], lat?, lng?}` |
| `POST` | `/api/collector/pickups/{rid}/photo` | `Collector` | Upload collection photo (<=10 MB) | Multipart `file` |

### 7.9 WhatsApp Simulator, Webhooks & Routing Proxy (`main.py`, `webhooks.py`, `routing.py`)
| Method | Endpoint | Auth | Purpose | Request / Notes |
|---|---|---|---|---|
| `GET` | `/api/wa/households` | Open | List households for simulator | — |
| `POST` | `/api/wa/start` | Open | Create/select household by 10-digit phone | `{phone}` |
| `GET` | `/api/wa/messages` | Open | Poll messages for household (`phone`, `after`) | Note: shows raw OTPs in simulator |
| `POST` | `/api/wa/send` | Open | Simulate inbound household WhatsApp message | `{phone, text?, kind?}` |
| `GET` | `/api/webhooks/whatsapp` | Meta `hub.verify_token` | Meta webhook verification challenge | Query: `hub.mode`, `hub.verify_token`, `hub.challenge` |
| `POST` | `/api/webhooks/whatsapp` | Meta `X-Hub-Signature-256` | Signed Cloud API inbound messages | HMAC-SHA256 verified against `WA_APP_SECRET` |
| `POST` | `/api/webhooks/gateway` | Query `token` | Indev gateway inbound messages | Constant-time compare against `WA_INBOUND_TOKEN` |
| `GET/POST` | `/api/routing/{path:path}` | Open | Reverse proxy to Valhalla routing service (`:8002`) | Streams response; 512 KB POST cap; 60s timeout |

---

## 8. Authentication and Authorization Flow

### Token & Session Design (`backend/app/auth.py`)
1. **Password Hashing:** `hashlib.pbkdf2_hmac("sha256", pw.encode(), b"pride-prototype", 100_000).hex()` (`services.py`).
2. **Sign-in (`POST /api/login`):**
   - Normalizes username (`strip().lower()`), checks `user.password_hash`, checks `can_sign_in(user)` (requires `user.active`, plus `partner.active` for `partner`, plus `collector.active` and `collector.partner.active` for `collector`).
   - Enforces client separation: `client="mis"` permits only `superadmin`/`power`; `client="app"` permits only `partner`/`collector`. Violations return HTTP 403.
   - Creates an `AuthSession` row with `jti = uuid4().hex` and `expires_at = now + JWT_REFRESH_DAYS` (default 7 days), logs a `LoginEvent` (with optional `lat`, `lng`, `device`), and signs two HS256 JWTs (`JWT_SECRET` or `backend/.jwt_secret`):
     - `access_token` (`typ="access"`, `exp=480 min` default, includes `role` and `sid=jti`)
     - `refresh_token` (`typ="refresh"`, `exp=sess.expires_at`)
   - Also returns `"token": access` for backwards compatibility with Partner App v2.1.
3. **Session Validation (`_live_session`):** Every authenticated call verifies JWT signature, `typ`, `AuthSession` existence, `revoked_at is None`, `expires_at > now`, and `can_sign_in(user)`, and throttles `user.last_seen_at` updates to once per 60s (swallowing SQLAlchemy errors so tracking never breaks a request).
4. **Revocation:** Logout (`POST /api/auth/logout`), password change (`POST /api/me/password`), admin password reset, deactivation, or sign-out-everywhere immediately set `revoked_at` on `AuthSession` rows, invalidating both access and refresh tokens.

### Role-Based Access Control (RBAC)
- **Four Roles:** `superadmin`, `power` (Web MIS), `partner`, `collector` (Mobile App).
- **15 MIS Modules (`MODULES`):** `dashboard`, `map`, `requests`, `alerts`, `households`, `questions`, `responses`, `reports`, `whatsapp`, `documents`, `masters`, `users`, `roles`, `settings`, `activity`.
- **Module Levels:** `none`, `view` (GET/HEAD), `edit` (GET/HEAD/POST/PUT/PATCH/DELETE).
- **`superadmin`:** Hardcoded `edit` across all 15 modules.
- **`power`:** Configured per module in `role_permission` table (`POWER_DEFAULT` fallback); `activity`, `roles`, and `users` are locked to `none` via `SUPER_ONLY`.
- **`OPEN_READS`:** `GET` requests to `/api/partners`, `/api/collectors`, `/api/zones`, and `/api/materials` are allowed for any authenticated web user.
- **Note on `auth.py:PATH_MODULE`:** Maps URL prefixes to modules; e.g., `/api/users` requires `users`, `/api/roles` requires `roles`, `/api/activity` and `/api/audit` require `activity`.

### Frontend Auth Flow (`web/src/api.js` & `App.jsx`)
- Stores `pride_mis_token` and `pride_mis_refresh` in `localStorage`.
- `authed()` injects `Authorization: Bearer <token>`. On HTTP 401 (except `/login`), `renew()` calls `POST /api/auth/refresh` using a module-level `renewing` promise mutex to avoid concurrent refresh storms. If renewal fails, tokens are cleared and `window.dispatchEvent(new Event("pride:logout"))` resets `user` state in `App.jsx`.

---

## 9. Main Application Workflows

1. **Pickup Request Lifecycle:**
   - **Booking (`new`):** Household books on WhatsApp (`bot.py`) choosing waste types, estimated kg (minimum 5.0 kg; <5 kg offers joining a collection drive), photo, address, zone, preferred date (next 14 days), and slot (10–12 or 15–17). Creates `Request` (`REQ-4501+`) with `status="new"`.
   - **Routing (`with_partner`):** Central team views `RequestDetail.jsx`, picks a partner from ranked `partner_options` (`covers_zone`, `covers_waste`, `denied_this`, `open`), and calls `POST /api/requests/{rid}/route`. Sends WhatsApp + app notification to agency. Agency may deny (`POST /api/partner/requests/{rid}/deny`), returning status to `new` and raising a `denied` alert.
   - **Assignment (`assigned`):** Agency assigns a collector & visit time (`POST /api/partner/requests/{rid}/assign`), resetting any prior visit/OTP state and notifying collector via app + WhatsApp.
   - **Visit (`acknowledged` → `on_the_way` → `arrived`):** Collector acknowledges → `send_otp()` sends collector name and 4-digit OTP to household. Collector starts journey → `Trip` opens and logs GPS trail (`TripPoint`). Collector arrives at door and validates OTP.
   - **Collection & Rating (`collected` → `rated`):** Collector (or agency as fallback without OTP) records kg per material + optional photo. Household is sent a WhatsApp summary and prompted for 1–5 punctuality and behaviour ratings.
2. **Operational Alerting (`services.py:refresh_late_alerts`):** Triggered automatically when `/api/stats`, `/api/alerts`, or `/api/live` is polled:
   - `late`: Open requests older than 72 hours (`SLA_HOURS = 72`).
   - `no_ack`: Assigned pickups unacknowledged beyond `ack_minutes` (default 30 min); notifies agency and reminds collector.
   - `stalled`: Active `on_the_way` trips with no `TripPoint` movement beyond `stalled_minutes` (default 20 min).
   - `denied` (on partner deny), `otp` (at 3 wrong tries and on lockout at `otp_tries` default 5), `far` (collection > `far_metres` default 500m from household), `low_rating` (punctuality or behaviour <= 2).
3. **Questionnaires & Campaigns:**
   - **Team-built sets (`fixed`):** Targeted by gender, age bands, season, festival, prior answer prerequisite, and `gap_days`.
   - **Personalised sets (`personal`):** Dynamically picks up to `max_q` (1–5) unanswered questions matching household profile/season/festival.
   - **Campaigns (`campaign`):** Builds individual `QuestionSet` plans per eligible household (`campaign_pick()`), balancing across question `section` themes. Admins can inspect `left_out`, swap/remove questions, exclude people, and launch (`POST /api/campaigns/{cid}/launch`).

---

## 10. Household and Request Management

- **Consent & DPDP Compliance:**
  - Households must agree to service data storage (`consent_service_at`) before using the menu.
  - Questionnaire consent (`consent_questions_at`) is separate; households selecting age `"Under 18"` must also confirm parent/guardian consent (`guardian_consent_at`) before receiving any survey questions.
  - Typing `STOP` sets `questions_opted_out = True`.
  - **DPDP Erasure (`POST /api/households/{hid}/erase`):** Requires typing the exact household code; blocked if an open pickup exists. Deletes `Message`, `Answer`, and `PersonaTrait` rows, clears `Query`/`QueryReply` text to `"(erased)"`, removes pickup photos and scrubs `Request.address`/`note`, and anonymizes `Household.phone` to `"erased-{code}"` while retaining aggregate pickup weights for reporting/partner accounting.
- **Phone Privacy:** MIS household/request/export views mask household phone numbers via `S.mask_phone()` (e.g., `XXXXX ••XXX`), whereas agency views (`full_phone=True`) and acknowledged collector views expose full contact numbers.
- **Weight Corrections:** Both the central team (`PUT /api/requests/{rid}/collected`) and the assigned partner (`PUT /api/partner/requests/{rid}/collected`) can adjust recorded material weights within `EDIT_DAYS = 7` days of collection without re-messaging the household.
- **Queries (`Queries.jsx`):** Free-text household WhatsApp messages that do not match `bot.FAQ` keywords create a `Query` (`Q-1001+`) auto-categorized by `guess_topic()`. Team replies go directly back to the household on WhatsApp.

---

## 11. Collector and Field Operations

- **Staged Privacy (`collector_api.py`):** While `status == "assigned"` and `stage == "assigned"`, `pickup_out()` hides `address`, `lat`, `lng`, `household.phone`, and `household_note`, exposing only the household's first name, zone, and assignment note. Once acknowledged, full details appear until status becomes `collected`/`rated`, at which point address and phone are hidden again.
- **GPS & Trip Lifecycle:**
  - `POST /api/collector/pickups/{rid}/start` opens a `Trip` (`mode`: `scooter` or `foot`, storing `planned_m`, `planned_s`).
  - `POST /api/collector/pickups/{rid}/location` accepts live single points or batches of up to 200 offline points; movements < 3m update `last_at` without adding `TripPoint` rows.
  - `refresh_late_alerts()` deletes `TripPoint` rows for trips ended more than `trail_days` (default 30) days ago.
- **Missed Visits (`POST /api/partner/requests/{rid}/missed`):** Resets visit/OTP/trip, returns request to `with_partner`, notifies collector via app + WhatsApp, and notifies household on WhatsApp only if the collector had already acknowledged.

---

## 12. WhatsApp Integration and Webhooks

1. **Bot Engine (`backend/app/bot.py` & `i18n.py`):**
   - Supports **English**, **Kannada**, **Hindi**, and **Tamil**.
   - Option matching (`I.choose`) accepts tapped button titles, translated labels, or 1-based numeric replies (`1`, `2`, `3`), and always stores answers in English for uniform reporting.
   - `parse_date()` accepts ISO dates from WhatsApp Flow `nfm_reply`, epoch seconds/ms timestamps, and typed Indian date formats.
2. **Outbound Gateway (`backend/app/wa_gateway.py`):**
   - Active only when `WA_GATEWAY_URL` and `WA_GATEWAY_KEY` are set, **and** either `WA_TEST_NUMBERS` matches the recipient's last 10 digits or `WA_SEND_TO_ALL=1`. Otherwise messages are only stored in `message` for the simulator.
   - Sends in fallback order: WhatsApp Flow (`whatsapp_date_flow.json` via `WA_DATE_FLOW_ID`) → Interactive Reply Buttons (<=3 options, <=20 char titles) / List (<=10 options, <=24 char titles) → Plain numbered text.
   - Logs all outbound attempts and responses to `backend/wa_outbound.log`.
3. **Inbound Webhooks (`backend/app/webhooks.py`):**
   - **Meta Cloud API:** `GET /api/webhooks/whatsapp` verifies `WA_VERIFY_TOKEN`; `POST /api/webhooks/whatsapp` verifies `X-Hub-Signature-256` against `WA_APP_SECRET` (returns `503` if unset).
   - **Indev Gateway:** `POST /api/webhooks/gateway?token=<WA_INBOUND_TOKEN>` verifies query token, logs raw JSON (up to 4000 chars) to `backend/wa_inbound.log`, parses Cloud API-shaped messages via `wa_gateway.parse_inbound()`, deduplicates message IDs in memory (`_seen`), auto-creates unknown `Household` rows, and dispatches to `bot.handle()`.
4. **Simulator (`/whatsapp`):** `web/src/pages/Demo.jsx` polls `/api/wa/messages` every 2 seconds and displays OTP messages, interactive button options, and photo upload simulation.

---

## 13. Routing and Mapping Service

- **Standalone Microservice (`routing/service.py`, port `8002`):**
  - Uses `valhalla.Actor` over `routing/data/valhalla.json` (built by `routing/build.sh` from Geofabrik/OSM France Karnataka `.osm.pbf`).
  - Enforces Karnataka bounding box (`lat` 11.5–18.6, `lng` 74.0–78.7) and caps motor scooter/car speed at `ROUTING_CITY_SPEED` (default 25 km/h, clamped 20–60).
  - Rate limit: 240 req/min per IP (`X-Forwarded-For` aware) on `/route`, `/matrix`, `/match`.
  - Endpoints: `GET /health`, `POST /route` (returns `distanceM`, `durationS`, decoded `[lat, lng]` `coords`, turn-by-turn `steps`), `POST /matrix` (up to 25×25), `POST /match` (map-snaps up to 2000 GPS points), `GET /basemap/{name}` (serves `bengaluru.pmtiles` / `.json` cut by `make_basemap.py`).
- **Backend Proxy (`backend/app/routing.py`):** Forwards `/api/routing/*` to `ROUTING_URL` (`http://127.0.0.1:8002`), streaming byte-range requests for PMTiles and returning HTTP 503 if the routing service is offline.
- **Frontend Maps:**
  - `LiveMap.jsx` and `RequestDetail.jsx` (`TripMap`) use `addBasemap()` (PMTiles with OpenStreetMap fallback) and `roadRoute()` to overlay planned dashed routes vs solid actual GPS trails (`t.trail`, downsampled server-side to <=400 points).
  - `Dashboard.jsx` (`ZoneMap`) uses `tile.openstreetmap.org` directly, locked to Bengaluru bounds.

---

## 14. Dashboard, Analytics and Reports

- **Dashboard (`GET /api/stats`, `Dashboard.jsx`):** Computes period metrics (`7`, `30`, `90`, `365` days, optional zone filter): request counts, pending stages, collected kg, >72h late counts, on-time %, turnaround buckets, zone table & circle map, daily sparkline (up to 30 days), material breakdown, WhatsApp household/message counts, and `events` feed (`GET /api/events`).
- **Reports (`backend/app/reports.py`, `Reports.jsx`):**
  - Lazy-loaded in `App.jsx` so `echarts` is code-split.
  - 8 `/api/reports/*` endpoints (`requests`, `materials`, `partners`, `collectors`, `zones`, `turnaround`, `ratings`, `engagement`) return Apache ECharts `dataset` payloads (`{dimensions, source}`) grouped by `day`, `week`, or `month` (max 731-day span). Partners can access their own subset (`collectors`, `requests`, `materials`, `turnaround`, `ratings`) but are blocked (`403`) from `partners`, `zones`, `engagement`, and CSV exports.
  - 7 CSV exports at `/api/exports/{name}.csv` (UTF-8 BOM, masked household phones).
- **Audit & Logs:**
  - `/api/activity` & `/api/activity.csv` (`ops.py`, superadmin-only): Immutable audit log of API calls, sign-ins/failures, OTPs (masked), alerts, exports.
  - `/api/audit` (`reports.py`, superadmin-only): Request `Event` table search.
  - `/api/notifications` (`reports.py`, admin `whatsapp` module): Outbound notification delivery log.

---

## 15. Document and Image Upload Handling

### Document Library (`backend/app/main.py`, `web/src/pages/Documents.jsx`)
- **Storage:** `backend/documents/` using randomized `secrets.token_hex(12) + ext` filenames.
- **Validation (`store_file`):** Allowed extensions (`DOC_TYPES`: `.pdf`, `.doc`, `.docx`, `.odt`, `.rtf`, `.txt`, `.md`, `.csv`, `.xls`, `.xlsx`, `.ods`, `.ppt`, `.pptx`, `.odp`, `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`, `.svg`, `.bmp`, `.tif`, `.tiff`); blocks `video/*` and `audio/*` by both browser MIME and extension-guessed MIME; max size **25 MB** (`DOC_MAX_BYTES`).
- **Features:** SHA-256 hash stored per document/version for duplicate detection; `draft` vs `published` status; `GET /api/documents/ai-ready` lists published, non-deleted metadata; full version history (`DocumentVersion`); audit trail (`DocumentEvent`); soft-delete (`deleted_at`) & restore.
- **Download Security:** `GET /api/documents/{did}/download` sets `X-Content-Type-Options: nosniff`; frontend `openFile()` (`web/src/api.js`) fetches with JWT blob and forces `.svg` files to download rather than opening inline in a new tab to prevent SVG script execution.

### Image Uploads (`backend/uploads/`)
- **Allowed types (`PHOTO_TYPES`):** `.jpg`, `.jpeg`, `.png`, `.webp`, `.heic`, `.heif`.
- **Profile Photo (`POST /api/me/photo`):** Max **5 MB**; saved as `user-{id}-{hex}{ext}`; served at `/uploads/{name}`.
- **Pickup Photo (`POST /api/partner/requests/{rid}/photo`, `POST /api/collector/pickups/{rid}/photo`):** Max **10 MB**; saved as `{REQ-CODE}-{hex}{ext}`; served at `/uploads/{name}`.

---

## 16. Environment Variables

*(Names, defaults, and purposes only — **no values** are included.)*

| Variable | Where Used | Default | Purpose |
|---|---|---|---|
| `DATABASE_URL` | `backend/app/db.py`, `migrate_sqlite_to_mysql.py` | `sqlite:///backend/pride.db` | SQLAlchemy DB connection string (`mysql+pymysql://...` or SQLite) |
| `JWT_SECRET` | `backend/app/auth.py` | Auto-generated in `backend/.jwt_secret` | HS256 JWT signing secret |
| `JWT_ACCESS_MINUTES` | `backend/app/auth.py` | `480` | Access token lifetime in minutes |
| `JWT_REFRESH_DAYS` | `backend/app/auth.py` | `7` | Refresh session lifetime in days |
| `ROUTING_URL` | `backend/app/routing.py` | `http://127.0.0.1:8002` | Upstream Valhalla routing service URL |
| `ROUTING_CITY_SPEED` | `routing/service.py` | `25` | Bengaluru motor vehicle speed cap (km/h, 20–60) |
| `WA_VERIFY_TOKEN` | `backend/app/webhooks.py` | `""` (503 if unset) | Meta WhatsApp webhook challenge verification token |
| `WA_APP_SECRET` | `backend/app/webhooks.py` | `""` (503 if unset) | Meta app secret for `X-Hub-Signature-256` HMAC check |
| `WA_GATEWAY_URL` | `backend/app/wa_gateway.py` | `""` | Indev WhatsApp gateway outbound message endpoint |
| `WA_GATEWAY_KEY` | `backend/app/wa_gateway.py` | `""` | Indev WhatsApp gateway API key (`Key` header) |
| `WA_WABA_NUMBER` | `backend/app/wa_gateway.py` | `""` | Business WhatsApp number (`wabaNumber` header) |
| `WA_INBOUND_TOKEN` | `backend/app/webhooks.py` | `""` (503 if unset) | Shared token query param for `/api/webhooks/gateway` |
| `WA_DATE_FLOW_ID` | `backend/app/wa_gateway.py` | `""` | Published/draft WhatsApp Flow ID for pickup calendar |
| `WA_DATE_FLOW_DRAFT` | `backend/app/wa_gateway.py` | `""` | Set to `1` to send Flow in `mode: "draft"` |
| `WA_DATE_FLOW_SCREEN` | `backend/app/wa_gateway.py` | `""` | Optional initial screen ID to pass `min_date`/`max_date` |
| `WA_TEST_NUMBERS` | `backend/app/wa_gateway.py` | `""` | Comma-separated phone whitelist for live WhatsApp sends |
| `WA_SEND_TO_ALL` | `backend/app/wa_gateway.py` | `""` | Set `1`/`true`/`yes` to send WhatsApp messages to all households |
| `INITIAL_ADMIN_USERNAME` | `backend/app/upgrade.py` | `""` | Username for `--admin-only` initial superadmin provisioning |
| `INITIAL_ADMIN_PASSWORD` | `backend/app/upgrade.py` | `""` | Password (>=12 chars) for `--admin-only` provisioning |
| `INITIAL_ADMIN_NAME` | `backend/app/upgrade.py` | `"Administrator"` | Display name for `--admin-only` provisioning |
| `INITIAL_ADMIN_PHONE` | `backend/app/upgrade.py` | `""` | Optional phone for `--admin-only` provisioning |
| `INITIAL_ADMIN_ADDRESS` | `backend/app/upgrade.py` | `""` | Optional address for `--admin-only` provisioning |
| `BASE` | `web/vite.config.js` | `"/"` | Vite build base path (e.g., `/bbc-ma/pride/`) |
| `VITE_API` | `web/src/api.js`, `web/src/map.js` | `${import.meta.env.BASE_URL}api` | Optional frontend API base URL override |
| `TZ` | `deploy/start-v2.sh`, `deploy-istage-v2.sh` | System TZ (`Asia/Kolkata` in deploy) | Ensures `datetime.now()` aligns with IST |

*Note:* `backend/.env` is currently present in the workspace and defines keys: `DATABASE_URL`, `WA_GATEWAY_URL`, `WA_GATEWAY_KEY`, `WA_WABA_NUMBER`, `WA_TEST_NUMBERS`, `WA_INBOUND_TOKEN`, `WA_DATE_FLOW_ID`, and `WA_DATE_FLOW_DRAFT`. `WA_PHONE_NUMBER_ID` is mentioned in `wa_gateway.py`'s docstring but is not read in code.

---

## 17. Local Development Setup

### 1. Backend (`backend/`)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# Option A: Initial superadmin only (clean DB, no demo data)
# Set INITIAL_ADMIN_USERNAME, INITIAL_ADMIN_PASSWORD (>=12 chars), INITIAL_ADMIN_NAME
python -m app.upgrade --admin-only

# Option B: Full demo seed (drops/recreates all tables with sample data)
python -m app.seed --reset
python -m app.upgrade

# Start FastAPI (note: web/vite.config.js currently proxies to port 8000; README.md/tests use 8001)
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend (`web/`)
```bash
cd web
npm ci              # or npm install
npm run dev         # Serves http://localhost:5173 (proxies /api and /uploads to 127.0.0.1:8000)
# Production build (also servable directly by FastAPI from web/dist):
npm run build
```

### 3. Routing Service (`routing/`, optional)
Requires Python 3.12+ (Linux/macOS bash environment for `build.sh`):
```bash
cd routing
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
bash build.sh                    # Downloads Karnataka OSM extract & builds Valhalla tiles (~3 GB RAM)
.venv/bin/python make_basemap.py # Cuts data/basemap/bengaluru.pmtiles (~37-40 MB)
.venv/bin/uvicorn service:app --host 127.0.0.1 --port 8002
```
Without this service running, the MIS falls back to OpenStreetMap tiles and `/api/routing/*` returns HTTP 503.

---

## 18. Deployment Architecture and Deployment Commands

Defined in `deploy/DEPLOY-V2.md`, `deploy/deploy-istage-v2.sh`, `deploy/deploy-istage-routing.sh`, `deploy/start-v2.sh`, `deploy/start-routing.sh`, and `deploy/htaccess-v2`:

- **Target Environment (`istage`):**
  - **Web MIS:** Built with `BASE=/bbc-ma/pride/ npx vite build` and rsynced to Apache web root (`/var/www/html/.../bbc-ma/pride/`). `.htaccess` (`htaccess-v2`) proxies `^api/(.*)$` and `^uploads/(.*)$` to `127.0.0.1:8011` (`[P,L]`), routes SPA paths to `index.html` with `Cache-Control: no-cache`, and serves `.apk` attachments.
  - **API:** Synced to `~/pride-v2-api` (excluding `.env`, `.jwt_secret`, `pride.db`, `uploads`, `documents`, `tests`, `.venv`). Runs `uvicorn app.main:app --host 127.0.0.1 --port 8011 --workers 1` via `setsid nohup` with `TZ=Asia/Kolkata`, kept alive by `@reboot` and `*/5 * * * *` cron jobs (`start-v2.sh`). Connects to MariaDB (`pride_v2`) via `~/pride-v2-api/.env` (`READ COMMITTED` isolation).
  - **Routing Service:** Synced to `~/pride-routing`, running `uvicorn service:app --host 127.0.0.1 --port 8002 --workers 1` with `@reboot` and `*/5 * * * *` cron watchdog (`start-routing.sh`).
- **Deployment Commands (from macOS/Linux bash):**
  - `bash deploy/deploy-istage-v2.sh` (or `--reset-data`) — Note: requires `../PRIDE-App-v3.0.apk` to exist above the project root.
  - `bash deploy/deploy-istage-routing.sh` (or `--rebuild`).
- **Legacy v1 Prototype:** `deploy-istage.sh`, `start.sh`, and `htaccess` target port `8010` (`/bbc-ma/prototype/`, `~/pride-api`, SQLite).

---

## 19. Testing Structure and Existing Tests

- **Frontend Tests:** `NOT IMPLEMENTED` (no unit, component, or E2E test suite in `web/`).
- **Backend Integration Scripts (`backend/tests/`):** Plain Python scripts using `urllib.request` against a live running API (default `http://127.0.0.1:8001`). They mutate live database state and rely on seeded sample credentials/data:
  1. `tests/collector_flow_test.py [base_url]` — Tests RBAC across all 4 roles, routing, agency assignment, collector app workflow (acknowledge, start, GPS location points, arrive, wrong/right OTP, collect, photo), live map trail, OTP masking, roles/settings updates, activity log filtering, and activity CSV export.
  2. `tests/endpoints_test.py [base_url]` — Tests JWT issue/refresh/tamper/expiry/logout/revocation, zone/material/partner/collector/user/help CRUD, switched-off user/partner enforcement, all 8 ECharts reports, CSV exports, Meta WhatsApp webhook GET/POST signature checks (reads `WA_VERIFY_TOKEN` and `WA_APP_SECRET` from `backend/.env`), and DPDP household erasure.
  3. `tests/flow_test.py [base_url]` — Tests end-to-end WhatsApp booking (English & Kannada), under-18 guardian consent, routing, partner denial/assignment, rating, Diwali questionnaire set, query reply, personalized sets, 7-day weight correction, campaign planning/launching, and document library upload/publish/delete/restore.
  4. `tests/book_pickups.py [base_url] [count] [--send]` — Utility to book sample pickups via `/api/wa/*`.
- **Pytest / Unit Test Suite:** `NOT IMPLEMENTED`.

---

## 20. Known Limitations, Bugs and Incomplete Features

1. **Dev Port Mismatch:** `web/vite.config.js` proxies `/api` and `/uploads` to `http://127.0.0.1:8000`, whereas `README.md` and all `backend/tests/*.py` scripts default to port `8001`.
2. **Frontend Error Parsing Bug (`web/src/api.js`):** FastAPI Pydantic HTTP `422` validation responses return `data.detail` as an array of error objects; `throw new Error(data.detail || ...)` coerces it to `[object Object]` in the UI.
3. **Render-Phase Mutation & Global State (`web/src/App.jsx`, `ui.jsx`):** `setPermissions(user)` is invoked synchronously inside `<Shell />` render, mutating module-level `let perms = {}` in `ui.jsx`. Logout and dropdown state rely on `window` custom events rather than React Context.
4. **Nullable Coordinate Crash Risk (`web/src/pages/Settings.jsx`):** Line 54 calls `z.lat.toFixed(4)` and `z.lng.toFixed(4)` without null guards.
5. **Polling Hook Limitations (`web/src/ui.jsx`):** `usePoll()` does not abort in-flight requests on unmount/dependency change (`AbortController`), does not pause when browser tabs are hidden, and most pages ignore the returned `error` state.
6. **Legacy/Out-of-Sync Files:**
   - `backend/app/testwhatsaap.py` is an unmounted older duplicate of `webhooks.py`.
   - `docs/api_catalogue.json` and `docs/openapi.json` do not include `/api/webhooks/gateway` (added in `webhooks.py`).
   - `docs/erd_a0.py` does not include the 5 v3 tables (`activity`, `app_setting`, `role_permission`, `trip`, `trip_point`), as noted in `README.md`.
7. **Simulated / Placeholder Features (`README.md`, `bot.py`, `main.py`):**
   - **AI Q&A & Document Knowledge Base:** `NOT IMPLEMENTED` — `bot.py` uses basic English keyword matching (`FAQ`), and `/api/documents/ai-ready` merely exposes metadata for a future RAG/AI step.
   - **Real Push Notifications (FCM):** `NOT IMPLEMENTED` — mobile clients poll `/api/me/notifications`.
   - **Mobile App (`mobile-flutter/`):** `NOT IMPLEMENTED` in this repository (referenced only in `README.md` and `deploy/DEPLOY-V2.md`).
   - **Mocked Household Coordinates:** `S.fill_coordinates()` assigns deterministic pseudo-random coordinates near zone centers until real WhatsApp location pins are integrated.
8. **Single-Worker Assumption for In-Memory State:** `wa_gateway._seen` (inbound deduplication) and `routing/service.py` (`_hits` rate limiter and `_actor` lock) are process-local in memory (`start-v2.sh` and `start-routing.sh` run `--workers 1`).

---

## 21. Important Configuration Files

| File | Role |
|---|---|
| `web/package.json` | Frontend dependencies (`react`, `vite`, `leaflet`, `echarts`, `protomaps-leaflet`) and npm scripts (`dev`, `build`, `preview`) |
| `web/vite.config.js` | Vite `base` subpath support (`BASE`), port `5173`, dev proxy (`/api`, `/uploads` -> `127.0.0.1:8000`) |
| `web/index.html` | HTML shell mounting `/src/main.jsx` into `#root` |
| `backend/requirements.txt` | Pinned Python dependencies for FastAPI, SQLAlchemy, PyMySQL, PyJWT |
| `backend/.env` | Local environment config (present in workspace; gitignored; holds `DATABASE_URL` and `WA_*` keys) |
| `routing/requirements.txt` | Routing service dependencies (`pyvalhalla`, `fastapi`, `uvicorn`, `pmtiles`) |
| `deploy/htaccess-v2` | Production Apache reverse-proxy, SPA fallback, cache headers, and `.apk` MIME rules |
| `.gitignore` | Excludes `.env`, `.jwt_secret`, `*.db`, `*.log`, `.venv/`, `node_modules/`, `dist/`, `backend/uploads/*`, `backend/documents/*` |
| `docs/schema.json`, `docs/openapi.json`, `docs/api_catalogue.json` | Exported schema and API documentation artifacts |

---

## 22. Security Considerations

- **Password Hashing:** Uses PBKDF2-HMAC-SHA256 (`100,000` iterations) in `services.py` with a hardcoded static salt (`b"pride-prototype"`). Changing this would invalidate existing password hashes unless a migration path is added.
- **JWT Storage:** Frontend `api.js` stores both `access_token` and `refresh_token` in `localStorage` (vulnerable if XSS is introduced; mitigated partially by React escaping and SVG download-only handling).
- **CORS Policy:** `main.py` and `routing/service.py` configure `CORSMiddleware` with `allow_origins=["*"]`.
- **Open Simulator & Public Endpoints:** `/api/wa/*` endpoints have no authentication and expose household messages (including raw OTPs via `/api/wa/messages`). Intended for demo/prototype environments only; should be gated or disabled for real production use.
- **OTP & Audit Hygiene:** OTPs are hashed with SHA-256 (`pride-otp:{request.id}:{code}`), masked in `Notification`, `Activity` (`activity.mask()`), and MIS conversation views (`masters.hide_otp()`), and locked after `otp_tries` wrong attempts. Passwords are never logged to `activity`.
- **Upload Safety:** Document uploads block video/audio and untrusted extensions, serve with `X-Content-Type-Options: nosniff`, and frontend `openFile()` forces `.svg` files to download rather than render inline.
- **Webhook Verification:** `/api/webhooks/whatsapp` enforces constant-time HMAC-SHA256 verification (`X-Hub-Signature-256`); `/api/webhooks/gateway` enforces constant-time query token comparison (`WA_INBOUND_TOKEN`).
- **Admin Provisioning (`upgrade.py --admin-only`):** Reads `INITIAL_ADMIN_*` exclusively from env vars, enforces >=12-character passwords and `^[a-z][a-z0-9._-]{2,39}$` usernames, never overwrites existing admins or promotes existing users, and logs exceptions internally without printing raw DB errors.

---

## 23. Current Project Status

Verified directly from the current workspace state:
- **Backend Environment:** `backend/.venv` (Python `3.11.9`) is installed; `backend/.env` is present with 8 configured keys (`DATABASE_URL`, `WA_GATEWAY_URL`, `WA_GATEWAY_KEY`, `WA_WABA_NUMBER`, `WA_TEST_NUMBERS`, `WA_INBOUND_TOKEN`, `WA_DATE_FLOW_ID`, `WA_DATE_FLOW_DRAFT`); `backend/.jwt_secret`, `backend/wa_inbound.log`, and `backend/wa_outbound.log` exist.
- **Local SQLite Database (`backend/pride.db`):** Populated with schema and data across 38 of 39 tables (including `5` zones, `6` materials, `3` partners, `13` collectors, `41` households, `19` `app_user` rows, `170` pickup requests, `683` messages, `116` activity logs, and `15` `role_permission` rows). *(MySQL database status outside this filesystem is **UNKNOWN**.)*
- **SQLite-to-MySQL Migration & Provisioning:** `backend/migrate_sqlite_to_mysql.py` is present; `backend/app/upgrade.py` includes isolated `ensure_admin()` (`--admin-only`) provisioning.
- **Frontend (`web/`):** `web/node_modules` is installed; `web/dist` has **not** been built (`False`). Frontend architecture remains the original single-file `api.js` + `ui.jsx` + `App.jsx` structure (refactoring has not been applied).
- **Routing (`routing/`):** `routing/data` has **not** been built locally (`False`).
- **Git Metadata:** Workspace root is not currently initialized as a `.git` repository.

---

## 24. AI Continuation Guide

Any AI assistant continuing work on this codebase MUST follow these operational rules:

1. **Read `PROJECT_CONTEXT.md` first** before exploring or proposing architectural changes.
2. **Inspect the actual source files** (e.g., `web/src/App.jsx`, `web/src/api.js`, `backend/app/main.py`, `backend/app/auth.py`, `backend/app/models.py`) before suggesting edits—never assume behavior from filenames or `docs/` alone (note `docs/api_catalogue.json` and `docs/erd_a0.py` have known drift).
3. **Understand existing architecture before modifying anything:** Respect the separation between Web MIS (`superadmin`, `power` via `role_permission` modules) and Mobile App (`partner`, `collector` APIs), and preserve existing request/response contracts expected by the external Flutter app.
4. **Preserve existing functionality:** Keep all working MIS workflows, `/whatsapp` simulator behavior, `BASE` subpath support, and `styles.css` UI intact unless a change is explicitly requested.
5. **Avoid unnecessary refactoring:** Keep changes minimal, targeted, and incremental; do not introduce new libraries or rewrite working pages without approval.
6. **Never expose secrets or personal data:** Never read, print, commit, or document values from `backend/.env`, `backend/.jwt_secret`, database user hashes, tokens, phone numbers, or logs (`wa_inbound.log`, `wa_outbound.log`).
7. **Provide exact file paths** and line/symbol references for every proposed or applied change.
8. **Explain database and API impact before implementation:** Note any `models.py` / `upgrade.py` (`NEW_COLUMNS`) implications, MySQL `READ COMMITTED` / `DOUBLE NULL` considerations, or endpoint contract changes before editing code.
9. **Run relevant tests and checks after modifications:**
   - Frontend: `cd web && npm run build` (and verify runtime behavior in browser/dev server).
   - Backend: Run `backend/tests/collector_flow_test.py` and `backend/tests/endpoints_test.py` against a test database (warning: they mutate data) and verify `upgrade.py` compatibility.
10. **Update `PROJECT_CONTEXT.md`** whenever significant architecture, database schema, API endpoints, environment variables, or workflows are added or changed.
