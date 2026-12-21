# Smart IT Asset & Subscription Management System

[![CI](https://github.com/maximus16042002-cmyk/it-asset-subscription-manager/actions/workflows/ci.yml/badge.svg)](https://github.com/maximus16042002-cmyk/it-asset-subscription-manager/actions/workflows/ci.yml)

An internal web app for tracking a company's IT assets (laptops, phones, monitors, network gear), who each asset is assigned to, and the software/cloud subscriptions the company pays for, with a dashboard that shows recurring costs, renewals coming up and warranties about to expire.

Built for the PayAssured Full Stack Internship assignment (brief saved in [ASSIGNMENT.md](ASSIGNMENT.md)).

- **Frontend:** React 19 + Vite (Node.js), React Router, Recharts
- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2
- **Database:** PostgreSQL 16

**Live demo:** https://itam-web.onrender.com (API docs: https://itam-api-pgji.onrender.com/docs). It runs on Render's free plan, so the first request after a quiet spell can take about a minute while the server wakes up.

**Demo logins** (from the sample data): `admin` / `Admin@2026` can do everything; `viewer` / `Viewer@2026` can only look. Change them on the Users page before storing real data.

![Dashboard](screenshots/01-dashboard.png)

---

## Contents

1. [Features implemented](#features-implemented)
2. [Technology stack](#technology-stack)
3. [Project structure](#project-structure)
4. [Prerequisites](#prerequisites)
5. [Quick start with Docker](#quick-start-with-docker-one-command)
6. [Manual installation](#manual-installation)
   - [Environment variables](#1-environment-variables)
   - [Database creation and configuration](#2-database-creation-and-configuration)
   - [Sample data setup](#3-sample-data-setup)
   - [Backend setup](#4-backend-setup)
   - [Frontend setup](#5-frontend-setup)
7. [Running the tests](#running-the-tests)
8. [API endpoint documentation](#api-endpoint-documentation)
9. [Business logic explanation](#business-logic-explanation)
10. [Database design](#database-design)
11. [Screenshots](#screenshots)
12. [Known limitations](#known-limitations)

---

## Features implemented

### Employee management
- Create, list and update employees (Employee ID, name, email, department, Active/Inactive).
- Employee ID and email are unique (checked case-insensitively; emails are stored in lower case).
- Filter by department and status, and search by name / ID / email.
- See the assets currently assigned to an employee.
- Only **Active** employees can receive new assets.

### IT asset management
- Register assets with all required fields. New assets are **Available** by default; an employee can optionally be chosen at creation time.
- Validation: unique Asset ID, purchase price > 0, warranty expiry not before the purchase date, purchase date not in the future.
- List page with Asset ID, name, category, brand, price, assigned employee, warranty expiry and status.
- Filters: category, status, assigned employee. Sorting: purchase price, purchase date (plus Asset ID and warranty expiry). Search: asset name, Asset ID or serial number.
- Detail page: edit details and notes, change status, assign / unassign.
- Assignment rules: assigning sets status to **Assigned**, unassigning sets it back to **Available**; assets that are Under Maintenance, Retired or already assigned cannot be assigned; an assigned asset must be unassigned before it can go to maintenance or be retired.
- **Assignment history** (bonus): every assign/unassign is recorded and shown on the detail page.

### Subscription management
- Register subscriptions with all required fields (8 categories, 4 billing cycles, 3 statuses, auto-renewal flag).
- Validation: cost > 0, licenses > 0, used licenses ≤ purchased licenses, next renewal date not before the start date. The same rules are re-checked on every update against the merged (old + new) values.
- List page with cost, billing cycle, next renewal, a license utilization bar and status. Subscriptions below 50% utilization are highlighted. Filters: status, billing cycle, category, "under 50% used"; search by name or provider; sorting.
- Detail page: edit everything, change status, update cost and license usage, modify the renewal date, toggle auto-renewal.
- **Renew** action for Active subscriptions: moves the next renewal date forward by one billing cycle using calendar months.
- **Renewal history** (bonus): every renewal is recorded with the old date, new date and cost at the time.

### Dashboard
- The 12 required summary cards (plus retired-asset and low-utilization counts in the API).
- 4 charts: monthly expense by subscription category, assets by status, license utilization per subscription, assets by category.
- Tables: Active subscriptions renewing within 30 days, non-retired assets whose warranty ends within 30 days.
- Every number is calculated by the backend from database rows on each request; "today" is the current date in IST.

### Sign-in and roles (bonus)
- Username + password sign-in (`POST /auth/login`) returns a signed JWT that the frontend sends as `Authorization: Bearer …`. Tokens expire after `JWT_EXPIRE_MINUTES` (8 hours by default).
- Two roles. **Admin** can create and change everything and manage users. **Viewer** can open every page and export CSV but sees no edit buttons, and the API answers `403` if a Viewer tries to change data anyway.
- The role is read from the database on every request, not trusted from the token, so demoting or deactivating a user takes effect at once.
- Passwords are stored as salted PBKDF2-SHA256 hashes (600,000 rounds, Python standard library). Wrong username and wrong password give the same message.
- An Admin cannot demote or deactivate themselves, and the last active Admin cannot be removed, so nobody gets locked out.

### CSV export and QR labels (bonus)
- **Export CSV** on the Employees, IT Assets and Subscriptions pages downloads exactly the rows on screen with the current filters and sort. Money has 2 decimals, dates are `YYYY-MM-DD`, and the file opens correctly in Excel (UTF-8 with BOM). Cells that start with `=`, `+`, `-` or `@` are prefixed with `'` so a note cannot run as a spreadsheet formula.
- Every asset page shows a **QR label** (asset ID, name and serial) that links to that asset in the app, with a **Print label** button that prints only the label.

### Budget and cost-saving suggestions (bonus)
- **Budget & Savings** page: an Admin sets a technology budget per month. The page shows spend for the month (monthly equivalent of Active subscriptions + assets bought that month), what is left, % used, and a status: Under budget, Near limit (90% or more) or Over budget. A 6-month chart compares spend with budget.
- **Cost-saving suggestions** from simple rules over Active subscriptions, most important first:
  - no licenses used → cancel or pause (saving = full monthly cost)
  - under 50% used → reduce to the number used (saving = cost of the unused licenses)
  - either of those and renewing within 30 days → review before the renewal date
  - 2+ subscriptions in the same category → check for overlap
  - paid monthly for over a year → ask the provider about yearly pricing
- A saving is only shown when it follows from our own cost and license data; there are no made-up vendor discounts, and each subscription counts once in the total.

### UI
- Sidebar navigation, responsive layout (sidebar becomes a menu on phones), client-side form validation that mirrors the backend, server errors shown next to the right field, loading spinners, empty states, confirmation dialogs for assign/unassign/renew, and toast messages after successful actions.

### Bonus items done
- Asset assignment history and subscription renewal history (extra tables).
- Authentication with Admin / Viewer roles, CSV export, asset QR labels, monthly budget vs spend, and cost-saving suggestions (described above).
- Automated API tests (pytest, 136 tests against a real PostgreSQL database) and Playwright end-to-end + axe-core accessibility tests (16 tests across desktop and mobile viewports, after a sign-in setup step).
- GitHub Actions CI running backend pytest, frontend production build, and Dockerized Playwright E2E tests on every push and pull request to `main`.
- Docker + Docker Compose setup.
- Swagger / OpenAPI documentation (FastAPI generates it: `/docs` and `/redoc`).

---

## Technology stack

| Layer | Choice | Why |
| --- | --- | --- |
| Frontend | React 19, Vite, React Router 7 | Fast dev server, simple component model |
| Charts | Recharts | Declarative React charts |
| Styling | Plain CSS with CSS variables | No extra framework to learn; one file (`frontend/src/styles.css`) |
| Backend | FastAPI | Type-hinted request validation and automatic Swagger docs |
| ORM | SQLAlchemy 2.x | Safe parameterised queries, row locking for assignments |
| Validation | Pydantic 2 | Same models validate input and shape output |
| Database | PostgreSQL 16 | `NUMERIC` money type, CHECK constraints, partial unique indexes |
| DB driver | psycopg 3 | Current PostgreSQL driver for Python |
| Tests | pytest + FastAPI TestClient | Runs the real API against a test database |

---

## Project structure

```
it-asset-subscription-manager/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app: CORS, routers, error handlers
│   │   ├── config.py            # settings from environment / .env
│   │   ├── database.py          # engine + per-request session
│   │   ├── models.py            # SQLAlchemy models (map onto db/schema.sql)
│   │   ├── enums.py             # allowed values (categories, statuses, cycles)
│   │   ├── errors.py            # one JSON error format for the whole API
│   │   ├── schemas/             # Pydantic request/response models
│   │   ├── routers/             # HTTP layer: employees, assets, subscriptions, dashboard, meta
│   │   └── services/            # business logic
│   │       ├── dates.py         #   IST "today", calendar-month renewal dates
│   │       ├── finance.py       #   monthly/annual equivalents, utilization, unused cost
│   │       ├── employees.py
│   │       ├── assets.py        #   assign / unassign rules
│   │       ├── subscriptions.py #   renew
│   │       └── dashboard.py     #   all dashboard aggregates
│   ├── scripts/init_db.py       # loads schema.sql + seed.sql without psql
│   ├── tests/                   # pytest suite (unit + API tests)
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── e2e/                     # Playwright E2E & axe-core accessibility tests
│   ├── src/
│   │   ├── api.js               # fetch wrapper, error handling
│   │   ├── format.js            # INR / date formatting
│   │   ├── validation.js        # client-side form rules
│   │   ├── hooks/useFetch.js    # loading / error / data state
│   │   ├── components/          # Layout, forms, toasts, shared UI bits
│   │   └── pages/               # the 8 required pages (+ 404)
│   ├── Dockerfile, nginx.conf
│   ├── playwright.config.js
│   └── package.json
├── db/
│   ├── schema.sql               # tables, constraints, indexes, triggers
│   └── seed.sql                 # sample data (dates relative to today in IST)
├── .github/workflows/ci.yml     # GitHub Actions CI (backend, frontend, e2e)
├── screenshots/
├── docker-compose.yml
├── .env.example
├── ASSIGNMENT.md                # copy of the brief
├── EXPLAIN.md                   # code walkthrough
└── README.md
```

The tests live in `backend/tests/` instead of a top-level `/tests` folder so they can import the `app` package directly.

---

## Prerequisites

Either **Docker Desktop** (for the one-command setup), or for a manual setup:

- Python 3.11 or newer (developed on 3.12)
- Node.js 20.19+ or 22.12+ and npm (developed on Node 26)
- PostgreSQL 14 or newer (developed on 16), running locally or in Docker

---

## Quick start with Docker (one command)

```bash
cp .env.example .env        # then set POSTGRES_PASSWORD (and the <your-password> parts) and JWT_SECRET
docker compose up --build
```

`cp` works in PowerShell, Git Bash, macOS and Linux; in the old Windows Command Prompt use `copy .env.example .env`.

- Frontend: http://localhost:8080
- API: http://localhost:8000, Swagger UI: http://localhost:8000/docs
- Sign in with `admin` / `Admin@2026` (or `viewer` / `Viewer@2026` for read-only)

The database container runs `db/schema.sql` and `db/seed.sql` automatically the first time. To start again from fresh sample data: `docker compose down -v` then `docker compose up --build`.

---

## Manual installation

```bash
git clone https://github.com/maximus16042002-cmyk/it-asset-subscription-manager.git
cd it-asset-subscription-manager
cp .env.example .env
```

### 1. Environment variables

All configuration lives in one `.env` file in the repository root (the backend and Vite both read it). `.env` is git-ignored; `.env.example` lists every variable.

| Variable | Used by | Example | Purpose |
| --- | --- | --- | --- |
| `DATABASE_URL` | backend | `postgresql+psycopg://itam:secret@127.0.0.1:5432/itam` | Main database |
| `TEST_DATABASE_URL` | tests | `postgresql+psycopg://itam:secret@127.0.0.1:5432/itam_test` | Throwaway DB for pytest (wiped each run) |
| `CORS_ORIGINS` | backend | `http://localhost:5173,http://127.0.0.1:5173` | Frontend origins allowed to call the API |
| `APP_TIMEZONE` | backend | `Asia/Kolkata` | Time zone for "today" (renewals, warranty) |
| `JWT_SECRET` | backend | 64 random hex characters | Signs login tokens. Required, at least 32 characters. Generate: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `JWT_EXPIRE_MINUTES` | backend | `480` | How long a sign-in lasts |
| `VITE_API_URL` | frontend | `http://127.0.0.1:8000` | Where the browser sends API requests |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | Docker Compose | `itam` / *your password* / `itam` | Database container credentials |

> On Windows, prefer `127.0.0.1` over `localhost`. `localhost` may resolve to IPv6 first, which makes every database connection wait ~20 seconds before falling back.

### 2. Database creation and configuration

> **No `psql` on your machine?** (common on Windows when PostgreSQL runs in Docker) Create the database below, skip the `psql` commands in steps 2 and 3, and after the backend setup (step 4) run `python scripts/init_db.py` from the `backend` folder. It creates the tables and loads the sample data using `DATABASE_URL`.

Create a user and database (any names work, as long as `DATABASE_URL` matches):

```sql
-- in psql as the postgres superuser
CREATE USER itam WITH PASSWORD 'choose-a-password';
CREATE DATABASE itam OWNER itam;
CREATE DATABASE itam_test OWNER itam;   -- only needed for the tests
```

Or start PostgreSQL in Docker without installing it:

```bash
docker run -d --name itam-pg -e POSTGRES_USER=itam -e POSTGRES_PASSWORD=choose-a-password \
  -e POSTGRES_DB=itam -p 5432:5432 postgres:16-alpine
```

Then create the tables:

```bash
psql "postgresql://itam:choose-a-password@127.0.0.1:5432/itam" -f db/schema.sql
```

`schema.sql` drops and recreates the tables, so it is safe to re-run on a dev database (it deletes existing data).

### 3. Sample data setup

```bash
psql "postgresql://itam:choose-a-password@127.0.0.1:5432/itam" -f db/seed.sql
```

No `psql`? Use `python scripts/init_db.py` after step 4, as noted in step 2.

The seed contains 6 employees, 13 assets and 10 subscriptions, covering:

- all 7 asset categories and all 4 asset statuses, all 4 billing cycles and all 3 subscription statuses
- 4 Active subscriptions renewing within 30 days, including one **exactly** 30 days out (boundary)
- a **Cancelled** subscription renewing in 12 days (must not appear in renewals or expenses) and an **Expired** one
- 4 non-retired assets with warranty ending within 30 days, plus a **Retired** asset whose warranty also ends soon (must not appear)
- 3 subscriptions under 50% license utilization, and an **Inactive** employee (cannot receive assets)
- the brief's worked example: Google Workspace ₹10,000 monthly, GitHub ₹24,000 yearly, AWS ₹30,000 quarterly

Dates in the seed are written relative to *today in IST* (`pg_temp.d(9)` = today + 9 days), so the dashboard always has upcoming items, whenever the file is loaded.

### 4. Backend setup

```bash
cd backend
python -m venv .venv
# Windows:  .venv\Scripts\activate        macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs (try every endpoint from the browser)
- Health check: http://127.0.0.1:8000/health

### 5. Frontend setup

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. For a production build: `npm run build` (output in `frontend/dist`).

---

## Running the tests

### Backend API & unit tests (`pytest`)

```bash
cd backend
# activate the virtual environment first (step 4) if this is a new terminal
# needs TEST_DATABASE_URL in .env; the database is created if it does not exist
python -m pytest
```

136 tests, about 15 seconds. The schema is built once per run from `db/schema.sql`, and before **each** API test the data is reloaded from `db/seed.sql`, so every test starts from the same data and the SQL files are tested too.

| File | What it covers |
| --- | --- |
| `test_business_logic.py` | Renewal date table from the brief, month-end clamping, leap years, year rollover, expense example from the brief (₹22,000 / ₹2,64,000), rounding, utilization and unused-license cost |
| `test_employees_api.py` | Create, uniqueness (case-insensitive), validation, department filter, update, 404s |
| `test_assets_api.py` | Defaults, validation, assign/unassign flow and every rule that blocks an assignment, status-change rules, filters, sorting, search |
| `test_subscriptions_api.py` | Calculated fields, validation on create and update, filters, renew (monthly from 31 Jan, quarterly), renew blocked when not Active, 404/422 |
| `test_edge_cases_api.py` | Out-of-range ids give 404 (and an empty list as a filter), search treats `%` and `_` literally, PATCH with `null` (clears notes, rejected for required fields), malformed JSON, oversized license counts |
| `test_dashboard_api.py` | Every summary card checked against the seed, cancelled/expired excluded, 30-day boundaries, retired assets excluded, breakdown totals add up |

### Frontend end-to-end & accessibility tests (`Playwright`)

Start the full stack from the repository root, then run the Playwright suite (first-time setup requires installing the Chromium browser binary):

```bash
docker compose up -d --build
cd frontend
npx playwright install chromium   # first time only
npm run test:e2e
```

16 tests (Chromium desktop + 375×812 phone viewport), creating unique records so the suite is re-runnable against a live database. A `setup` step signs in once as the demo Admin and the other tests reuse that login:

| File | What it covers |
| --- | --- |
| `e2e/app.spec.js` | Dashboard metrics vs API, employee create & duplicates, asset register/assign/unassign/history, inactive employee exclusion, low-utilization highlighting, subscription renewal, edit persistence across reload, filters/sorting/literal `%` search/sidebar reset, client-side required field validation |
| `e2e/mobile.spec.js` | Phone viewport (`375×812`) zero horizontal overflow and mobile navigation drawer |
| `e2e/bonus.spec.js` | Sign-in redirect and wrong password, Viewer sees no edit actions and cannot open admin pages, QR label shown, CSV export matches the filtered list, setting a budget changes the status, cost-saving suggestions shown |
| `e2e/a11y.spec.js` | `@axe-core/playwright` scan across all 8 mandatory pages plus Budget, Users and Sign in (fails on serious/critical violations) |

To point Playwright at the Vite dev server instead of Docker Compose: `E2E_BASE_URL=http://localhost:5173 npm run test:e2e`.

GitHub Actions CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs all three checks (`backend` pytest, `frontend` build, and Dockerized `e2e`) automatically on every push and pull request to `main`.

---

## API endpoint documentation

Base URL: `http://127.0.0.1:8000`. Full interactive docs: **`/docs`** (Swagger) and **`/redoc`**.

**Conventions**
- JSON in and out. Dates are `YYYY-MM-DD`; timestamps are ISO 8601. Money is INR, returned as a number with 2 decimals.
- Lists return `{"items": [...], "count": n}`.
- Errors always return:
  ```json
  {"error": {"code": "VALIDATION_ERROR", "message": "purchase_price: must be greater than 0",
             "details": [{"field": "purchase_price", "message": "must be greater than 0"}]}}
  ```
- Status codes: `200` OK, `201` created, `404` unknown id, `409` conflict (duplicate value or an action the current state does not allow, e.g. assigning a retired asset), `422` invalid input. Unknown body fields are rejected with 422. Ids that cannot exist (0, negative, or too large for the database) return 404. In a PATCH body, `null` clears `notes`; `null` for any other field is a 422. Unexpected server errors still return the same JSON error shape (`500`, code `INTERNAL_ERROR`).
- `{id}` is the database id (`employees.id`, `assets.id`, `subscriptions.id`), not the human code like `EMP001`.
- **Sign-in:** every endpoint except `POST /auth/login` and `GET /health` needs `Authorization: Bearer <access_token>`. Without a valid token: `401 UNAUTHORIZED`. A Viewer calling a `POST`/`PATCH`/`PUT`: `403 FORBIDDEN`. In Swagger, call `/auth/login`, click **Authorize** and paste the token.

### Sign-in and users

| Method & path | Who | Description |
| --- | --- | --- |
| `POST /auth/login` | anyone | `{"username", "password"}` → `access_token`, `token_type`, `expires_in` (seconds), `user` |
| `GET /auth/me` | signed in | The current user |
| `GET /users` | Admin | All users |
| `POST /users` | Admin | `username` (3–40 of `a-z 0-9 . _ -`, saved lower case), `full_name`, `password` (8+ characters), `role` (`Admin`/`Viewer`, default `Viewer`) |
| `PATCH /users/{id}` | Admin | `full_name`, `role`, `is_active`, `password` (reset) |

Reads (`GET`) need any signed-in user; creating and changing data needs an Admin.

### Employees

| Method & path | Description | Query / body |
| --- | --- | --- |
| `GET /employees/export` | CSV download | same filters as the list |
| `POST /employees` | Create | `employee_id`, `employee_name`, `email`, `department`, `employment_status` (default `Active`) |
| `GET /employees` | List | `department`, `status` (`Active`/`Inactive`), `search` |
| `GET /employees/{id}` | One employee + `assigned_assets` | |
| `PATCH /employees/{id}` | Update any field | any subset of the create fields |

### IT assets

| Method & path | Description | Query / body |
| --- | --- | --- |
| `POST /assets` | Register | `asset_code`, `asset_name`, `asset_category`, `brand`, `model`, `serial_number`, `purchase_date`, `purchase_price`, `warranty_expiry_date`, optional `asset_status` (default `Available`), optional `assigned_employee_id`, `notes` |
| `GET /assets` | List | `category`, `status`, `assigned_employee_id`, `search` (name, Asset ID, serial), `sort_by` (`purchase_price`, `purchase_date`, `asset_name`, `asset_code`, `warranty_expiry_date`, `created_at`), `order` (`asc`/`desc`) |
| `GET /assets/export` | CSV download | same filters and sort as the list |
| `GET /assets/{id}` | One asset + `assignment_history` | |
| `PATCH /assets/{id}` | Update details, status or notes | any subset of the create fields except the assignment |
| `POST /assets/{id}/assign` | Assign to an employee | `{"employee_id": 3}` |
| `POST /assets/{id}/unassign` | Unassign | no body |

Example: `GET /assets?status=Available&category=Laptop&sort_by=purchase_price&order=desc`

Each asset also includes `warranty_days_left` and `warranty_expiring_soon` (≤ 30 days, not retired).

### Subscriptions

| Method & path | Description | Query / body |
| --- | --- | --- |
| `POST /subscriptions` | Register | `subscription_name`, `service_provider`, `subscription_category`, `subscription_cost`, `billing_cycle`, `subscription_start_date`, `next_renewal_date`, `total_licenses`, `used_licenses`, `subscription_status` (default `Active`), `auto_renewal`, `notes` |
| `GET /subscriptions` | List | `status`, `billing_cycle`, `category`, `search`, `low_utilization` (`true`/`false`), `renewing_within_days`, `sort_by` (`next_renewal_date`, `subscription_cost`, `subscription_name`, `service_provider`, `created_at`), `order` |
| `GET /subscriptions/export` | CSV download | same filters and sort as the list |
| `GET /subscriptions/{id}` | One subscription + `renewal_history` | |
| `PATCH /subscriptions/{id}` | Update details, status, cost, license usage, renewal date, auto-renewal | any subset of the create fields |
| `POST /subscriptions/{id}/renew` | Renew (Active only) | no body; returns `message`, `renewal`, `subscription` |

Example: `GET /subscriptions?status=Active&billing_cycle=Monthly`

Each subscription also includes the calculated fields `monthly_equivalent_cost`, `annual_equivalent_cost`, `unused_licenses`, `license_utilization_pct`, `low_utilization`, `unused_license_monthly_cost`, `days_until_renewal` and `counts_toward_expenses`.

### Dashboard

| Method & path | Description |
| --- | --- |
| `GET /dashboard/summary` | The 12 cards: asset counts by status, total purchase value, active subscriptions, monthly/annual expense, renewals and warranty expiries within 30 days, unused licenses and their monthly cost (+ `as_of_date`, `retired_assets`, `low_utilization_subscriptions`) |
| `GET /dashboard/expenses` | Monthly and annual equivalent spend of Active subscriptions, grouped `by_category` and `by_provider`, with totals |
| `GET /dashboard/upcoming-renewals?days=30` | Active subscriptions renewing between today and today + `days` (IST, both ends included) |
| `GET /dashboard/warranty-expiring?days=30` | Non-retired assets whose warranty ends between today and today + `days` |
| `GET /dashboard/asset-distribution` | Asset counts by category and by status |
| `GET /dashboard/license-utilization` | Active subscriptions sorted by utilization, lowest first |
| `GET /dashboard/recommendations` | Cost-saving suggestions with `severity`, `detail`, `estimated_monthly_saving` (or `null`), and the monthly / annual total |

### Budget

| Method & path | Description |
| --- | --- |
| `GET /budget?month=YYYY-MM` | Budget vs spend for a month (default: this month in IST): `budget`, `subscription_spend`, `asset_purchases`, `total_spend`, `remaining`, `used_pct`, `status`, `spend_by_category`, 6-month `history` |
| `GET /budget/months` | Every month that has a budget |
| `PUT /budget/{YYYY-MM}` | Admin: set or replace that month's budget `{"amount": 150000, "notes": "…"}` |

### Helpers

| Method & path | Description |
| --- | --- |
| `GET /meta/options` | Allowed values for every dropdown and the existing departments |
| `GET /health` | API + database check |

---

## Business logic explanation

All of it is in `backend/app/services/`. Money uses Python `Decimal` (exact), stored as `NUMERIC(12,2)`.

**Monthly and annual equivalent cost** (`finance.py`)

| Billing cycle | Monthly equivalent | Annual equivalent |
| --- | --- | --- |
| Monthly | cost | cost × 12 |
| Quarterly | cost ÷ 3 | cost × 4 |
| Half-Yearly | cost ÷ 6 | cost × 2 |
| Yearly | cost ÷ 12 | cost |

Totals add up the **unrounded** values and round to 2 decimals only at the end (half-up), so three ₹1,499 yearly subscriptions give ₹374.75/month, not 3 × ₹124.92 = ₹374.76. Only **Active** subscriptions count toward expenses; Expired and Cancelled ones are excluded.

**License utilization:** `used ÷ purchased × 100`. A subscription is "low" when this is **below** 50% (exactly 50% is not low). **Unused licenses** = purchased − used.

**Estimated unused license cost (per month):** `monthly equivalent × unused ÷ purchased`. Example: ₹10,000/month, 20 licenses, 12 used → ₹4,000. This is a cost allocation, not guaranteed savings.

**Renewal dates** (`dates.py`): renewing adds 1, 3, 6 or 12 **calendar months**, not a fixed number of days. If the target month is shorter, the last day of that month is used (31 Jan + 1 month = 28 Feb, or 29 Feb in a leap year). To avoid drifting (31 Jan → 28 Feb → 28 Mar …), when the current renewal date was clamped to a month end, the next one goes back to the start date's day (31 Jan → 28 Feb → **31 Mar**). Only Active subscriptions can be renewed; each renewal is stored in `subscription_renewals`.

**IST dates:** "today" is always `datetime.now(Asia/Kolkata).date()`, whatever time zone the server runs in. "Within 30 days" means `today ≤ date ≤ today + 30`, both ends included.

**Asset assignment** (`assets.py`)
- Allowed only when the asset is **Available** and the employee is **Active**. Otherwise the API answers `409` with the reason.
- Assign sets status `Assigned` and opens a history row; unassign sets `Available` and closes it.
- The asset row is locked (`SELECT … FOR UPDATE`) during assign/unassign, so two people assigning the same laptop at the same moment cannot both succeed.
- Status `Assigned` cannot be set through PATCH; an assigned asset must be unassigned before going to Under Maintenance or Retired.
- Making an employee Inactive does not take back assets they already hold (the brief only blocks *new* assignments); the UI warns when this happens.

**Dashboard:** asset numbers come from SQL `COUNT`/`SUM … GROUP BY`. Subscription numbers loop over the Active rows and reuse the same `finance.py` functions as the list page, so the two can never disagree. Total purchase value includes retired assets (it is the value of everything bought).

---

## Database design

Tables required by the brief: `employees`, `assets`, `subscriptions`, with every listed column. Two extra tables:

- `asset_assignments(asset_id, employee_id, assigned_at, unassigned_at)`: assignment history. A partial unique index (`WHERE unassigned_at IS NULL`) allows only one open assignment per asset.
- `subscription_renewals(subscription_id, previous_renewal_date, new_renewal_date, billing_cycle, cost_at_renewal, renewed_at)`: renewal history.
- `users(username, full_name, password_hash, role, is_active)`: sign-in accounts. `username` is unique and must be lower case (`CHECK`); `role` is `Admin` or `Viewer`.
- `monthly_budgets(budget_month, amount, notes)`: one row per month, keyed by the 1st of the month (`CHECK` on the day), `amount > 0`.

Integrity rules are enforced in the database as well as in the API, so bad data cannot get in even by direct SQL:

- Case-insensitive uniqueness: unique indexes on `upper(employees.employee_id)` (`uq_employees_employee_id`) and `upper(assets.asset_code)` (`uq_assets_asset_code`), plus `UNIQUE` on `employees.email` (enforced lower case via `CHECK`)
- `CHECK` constraints for every enum value, `purchase_price > 0`, `subscription_cost > 0`, `total_licenses > 0`, `0 ≤ used_licenses ≤ total_licenses`, `warranty_expiry_date ≥ purchase_date`, `next_renewal_date ≥ subscription_start_date`
- `ck_assets_assignment_consistent`: status is `Assigned` **if and only if** `assigned_employee_id` is set
- Foreign keys: `assets.assigned_employee_id → employees.id` (nullable, `ON DELETE RESTRICT`), history tables → their parents
- Indexes on the filtered/sorted columns: asset category, status, assigned employee, warranty expiry, serial number; subscription status, billing cycle, category, next renewal date; employee department and status
- `updated_at` kept current by a trigger
- Enum-like columns are `VARCHAR` + `CHECK` instead of PostgreSQL `ENUM` types, so adding a category later is a single `ALTER TABLE` on the constraint

---

## Screenshots

| | |
| --- | --- |
| ![Dashboard](screenshots/01-dashboard.png) Dashboard | ![Asset list](screenshots/02-asset-list.png) IT asset list |
| ![Asset detail](screenshots/03-asset-detail.png) IT asset detail | ![Subscription list](screenshots/04-subscription-list.png) Subscription list |
| ![Subscription detail](screenshots/05-subscription-detail.png) Subscription detail | ![Employees](screenshots/06-employees.png) Employee management |

---

## Known limitations

- **Sign-in is basic.** There is no self-service password reset, no lock-out after repeated wrong passwords, and no way to cancel a token before it expires (deactivating the user does stop it, because the user is checked on every request). The token is kept in `localStorage`; an `HttpOnly` cookie would be safer against XSS.
- **Budget spend is an estimate.** There is no record of when a subscription was active in the past, so every month's subscription spend uses today's Active subscriptions. Asset purchases per month are exact.
- **No delete endpoints.** The brief does not ask for them; records are retired/deactivated instead, which also keeps history intact.
- **No pagination.** Lists return every matching row, which is fine for hundreds of records but would need `limit`/`offset` for thousands.
- **Renewal is manual.** Auto-renewal is stored and shown, but nothing renews or expires subscriptions automatically when the date passes (the brief says auto-renewal is informational). An Active subscription whose date has passed is shown as "overdue".
- **Schema changes are plain SQL**, not versioned migrations (e.g. Alembic). Re-running `schema.sql` wipes the data.
- **Single currency (INR).**
- The backend API and business logic are covered by 136 `pytest` tests, and the frontend is covered by 16 Playwright E2E and `axe-core` accessibility tests; isolated React component unit tests were not added.
- **The live demo is a free-tier deployment** (`render.yaml`): the server sleeps when idle, and Render's free PostgreSQL database is deleted 30 days after it was created. Anyone can sign in with the demo accounts and change the sample data.
