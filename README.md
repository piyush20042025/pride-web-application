# PRIDE: central MIS, API and routing (web application)

PRIDE is a waste-collection service for households in Bengaluru, run by BBC Media Action,
Saamuhika Shakti and Hasiru Dala, built by InDev Consultancy. Version 3, 22 November 2026.

| Part | Who uses it | Built with | Folder |
|---|---|---|---|
| Central MIS | Super admin and power users (central team) | React 18, Vite, Leaflet, Apache ECharts | `web/` |
| API and data | Everything below | Python 3.11, FastAPI, SQLAlchemy, MySQL or MariaDB | `backend/` |
| Road routes and map | MIS and mobile app, through the API | Valhalla (open source), OpenStreetMap, PMTiles | `routing/` |
| Mobile app | Agencies and waste collectors | Flutter, Android | separate bundle (`mobile-flutter/`) |
| Household WhatsApp chat | Households (simulated) | React page inside the MIS, `/whatsapp` | `web/src/pages/Demo.jsx` |

Live test copy: https://istage.indevconsultancy.com/bbc-ma/pride/

## The workflow

1. A household books a pickup on WhatsApp: consent, language (English, Hindi, Kannada, Tamil), profile, waste type, amount, address, time, photo.
2. The request appears in the MIS. The central team sends it to an agency; agencies covering the zone and waste type are suggested first.
3. The agency assigns one of its waste collectors in the app, or declines with a reason (the central team is alerted).
4. The collector gets an app notification and a WhatsApp message, and taps **I'll collect this**. Only then does the household get the collector's name, the time and a 4-digit OTP on WhatsApp.
5. The collector taps **Start journey**: the app shows the road route, and the collector's position is shared every 15 seconds (while the app is open) until **I've arrived**. The MIS live map shows the trail.
6. At the door the household gives the OTP. The right OTP opens the collection form: kg per waste type and an optional photo. Five wrong tries lock it; the agency or the central team can send a new OTP.
7. The household rates the visit on WhatsApp. Ratings show in the MIS and the app.
8. Questionnaires and campaigns go out on WhatsApp, targeted by gender, age, season and festival; answers build each household's persona.
9. Alerts: declined, past 72 hours, not acknowledged, stalled on the way, OTP locked, collected far from the household, low rating.

All messages go on WhatsApp; there is no SMS anywhere.

## Users and roles

| Role | Signs in on | Can do |
|---|---|---|
| Super admin (`superadmin`) | Web MIS | Everything, including users, roles, settings and the activity log |
| Power user (`power`) | Web MIS | What the super admin allows per module (none, view, edit); never users, roles or the activity log |
| Agency (`partner`) | Mobile app | Assign pickups to its collectors, manage them, see its reports |
| Waste collector (`collector`) | Mobile app | Its own pickups: acknowledge, journey, OTP, record the collection |

Sample sign-ins (test values from the sample data only):

| User | Password | Role |
|---|---|---|
| admin | admin123 | Super admin |
| meera, arjun | power123 | Power users |
| naresh, priya, ravi | 123456 | Agencies |
| shravan, lakshmamma, muniraju, and other first names | 123456 | Waste collectors |

## Run it on your machine

You need Python 3.11, Node 22, and MySQL 8 or MariaDB (SQLite works for a quick look).

**1. Database (MySQL or MariaDB), once:**

```sql
CREATE DATABASE pride CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'pride'@'localhost' IDENTIFIED BY 'choose-a-password';
GRANT ALL PRIVILEGES ON pride.* TO 'pride'@'localhost';
```

Then create `backend/.env` (never commit it):

```
DATABASE_URL=mysql+pymysql://pride:choose-a-password@localhost:3306/pride?charset=utf8mb4
```

Without `DATABASE_URL` the API uses a SQLite file, `backend/pride.db`.

**2. API:**

```bash
cd backend
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app.seed --reset      # tables and sample data (drops everything first)
.venv/bin/python -m app.upgrade           # brings an existing database up to date; safe to run again
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

API documentation while it runs: http://127.0.0.1:8001/api/docs

**3. Web MIS:**

```bash
cd web
npm ci
npm run dev            # http://localhost:5173, passes /api to port 8001
```

Or build it once and let the API serve it: `npm run build`, then open http://127.0.0.1:8001.
The household's WhatsApp chat is at `/whatsapp` (no sign-in).

**4. Road routes and map (optional):** see `routing/README.md`. Without it the MIS falls back to
OpenStreetMap tiles, and routes answer "The routing service is not running".

## Settings (environment variables or `backend/.env`)

| Name | Default | What it does |
|---|---|---|
| `DATABASE_URL` | SQLite file | Database connection |
| `JWT_SECRET` | made on first start, saved in `backend/.jwt_secret` | Signs sign-in tokens |
| `JWT_ACCESS_MINUTES` | 480 | How long a sign-in token lasts |
| `JWT_REFRESH_DAYS` | 7 | How long the app can renew it |
| `ROUTING_URL` | http://127.0.0.1:8002 | Where the routing service listens |
| `WA_VERIFY_TOKEN`, `WA_APP_SECRET` | none | For the real WhatsApp Business webhook (`app/webhooks.py`) |

OTP length, tries, acknowledgement time, tracking interval and similar are in the database
(table `app_setting`) and are changed in the MIS under Settings.

## Code layout

```
backend/app/
  main.py           requests, partners, households, dashboard, the main workflow endpoints
  collector_api.py  the collector's app: acknowledge, journey, location, OTP, collection
  ops.py            notifications, live map, roles, settings, activity log
  auth.py           JWT sign-in, roles, permissions per module
  services.py       workflow rules shared by all endpoints (assign, OTP, trips, alerts)
  activity.py       activity log: who, when, IP address, which app
  masters.py        zones, waste types, agencies, collectors, users, help
  reports.py        ECharts reports, CSV exports, message logs
  bot.py, i18n.py   WhatsApp chatbot and its four languages
  routing.py        passes /api/routing/* to the routing service
  webhooks.py       real WhatsApp webhook (not switched on in the test copy)
  models.py         39 tables; seed.py, samples.py sample data; upgrade.py schema upgrades
backend/tests/      collector_flow_test.py (42 checks), endpoints_test.py (74), flow_test.py,
                    book_pickups.py (adds sample pickups)
web/src/            App.jsx (menu and pages), api.js (JWT), map.js, ui.jsx, pages/
routing/            service.py, build.sh, make_basemap.py
deploy/             istage deploy scripts; DEPLOY-V2.md explains the server setup
docs/               schema.json, api_catalogue.json (141 endpoints), openapi.json, ERD generator (A0 poster)
wishlist1.md        the change requests and decisions so far, with dates
```

Regenerate the documents after changing models or endpoints:

```bash
cd backend
PYTHONPATH=. .venv/bin/python ../docs/export_schema.py ../docs/schema.json
PYTHONPATH=. .venv/bin/python ../docs/api_catalogue.py ../docs/api_catalogue.json
```

The A0 entity diagram (`docs/erd_a0.py`, needs `reportlab`) does not yet place the five v3 tables
(`activity`, `app_setting`, `role_permission`, `trip`, `trip_point`), so it stops with "Tables out of sync".
Add them to its `TABLES` layout before drawing it again.

## Tests

With the API running on port 8001:

```bash
cd backend
.venv/bin/python tests/collector_flow_test.py http://127.0.0.1:8001
.venv/bin/python tests/endpoints_test.py http://127.0.0.1:8001
```

They change the data (and `endpoints_test.py` adds test zones and users), so reseed afterwards.
`flow_test.py` needs fresh sample data, and its festival question set only works near the sample festival dates.

## Things to know

- **MariaDB versus MySQL:** the API runs every request at READ COMMITTED. At its default level
  MariaDB 11.6 and later refuses updates to a row another request has just changed (error 1020).
- **Schema changes:** add new columns to `NEW_COLUMNS` in `app/upgrade.py` so existing databases
  get them with `python -m app.upgrade`.
- **Activity log:** every change goes through `activity.act()`; OTPs and passwords are never written to it.
- **OTP:** only a hash is stored. The real code goes only into the household's WhatsApp message; the MIS shows "••••".

## What is simulated

- **WhatsApp:** messages are stored and shown in the `/whatsapp` page instead of being sent. Going live needs a WhatsApp Business provider, Meta-approved templates and the webhook settings above.
- **Push notifications:** the app checks the server every 8 seconds while open and shows an Android notification. Going live would use Firebase.
- **Location:** shared only while the app is open and in front.
- **Household map positions** are sample values near zone centres.
- **AI answers:** free-text questions are matched to approved FAQs by keyword.
- **Festival dates** are samples; check them each year.
