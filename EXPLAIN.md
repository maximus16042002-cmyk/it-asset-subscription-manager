# How this code works (walkthrough for the interview)

This file explains the project in the order you would explain it to an interviewer: the big picture, one request traced end to end, each folder, the decisions behind them, and how to make the kinds of changes they may ask for live.

---

## 1. The big picture in one paragraph

The browser runs a **React** app (frontend). When a page needs data it calls the **FastAPI** backend over HTTP with JSON (REST). The backend checks the input, applies the business rules, and reads/writes **PostgreSQL** through **SQLAlchemy**. The database has its own constraints as a last line of defence. Nothing is calculated in the browser that the server does not also calculate: the dashboard numbers come straight from the API.

```
Browser (React, port 5173)
   │  fetch('/assets?status=Available')            frontend/src/api.js
   ▼
FastAPI router  (HTTP: parse query, validate body) backend/app/routers/assets.py
   ▼
Service function (business rules)                  backend/app/services/assets.py
   ▼
SQLAlchemy model → SQL                             backend/app/models.py
   ▼
PostgreSQL (tables, CHECK constraints, indexes)    db/schema.sql
```

**Three layers in the backend, and why:**

| Layer | Folder | Its only job |
| --- | --- | --- |
| Router | `app/routers/` | Turn HTTP into a Python call: path/query params, request body, status code, response model |
| Schema | `app/schemas/` | Describe what JSON is allowed in and what goes out (Pydantic) |
| Service | `app/services/` | The rules: "only Available assets can be assigned", "renew = + 1 billing cycle" |

Routers are thin (2–3 lines each). If the interviewer asks "where is the rule that X?", the answer is almost always `app/services/`.

---

## 2. Trace one request: assigning a laptop

You click **Assign** on the asset detail page and pick an employee.

1. **`frontend/src/pages/AssetDetail.jsx` → `AssignDialog.submit`** calls
   `api.post('/assets/3/assign', { employee_id: 5 })`.
2. **`frontend/src/api.js`** sends the `fetch`. If the response is not 2xx it throws an `ApiError` that carries the server's message and a `fieldErrors` map.
3. **`backend/app/routers/assets.py` → `assign_asset`**: FastAPI has already
   - converted `3` in the path to an `int` (a non-number gives 422 automatically),
   - validated the body against `AssignRequest` (must contain an integer `employee_id`),
   - opened a DB session via `Depends(get_db)`.
   It calls `service.assign_asset(db, 3, 5)`.
4. **`backend/app/services/assets.py` → `assign_asset`**
   - `get_asset_or_404(db, 3, lock=True)` runs `SELECT … FROM assets WHERE id = 3 FOR UPDATE`. The row lock means a second request assigning the same asset waits until this one finishes, then sees status `Assigned` and is refused. This is how "an asset cannot be assigned to two employees at once" holds even under concurrency.
   - `get_employee_or_404` loads the employee (404 if missing).
   - `_check_can_assign` raises a **409 Conflict** if the employee is Inactive, if the asset is already Assigned, or if it is Under Maintenance / Retired.
   - `_assign` sets `assigned_employee_id` and `asset_status = 'Assigned'` and adds an `AssetAssignment` history row.
   - `db.commit()` writes everything in **one transaction**: either all three changes happen or none.
5. PostgreSQL checks `ck_assets_assignment_consistent` (status is Assigned **iff** an employee is set) and the partial unique index (only one open history row per asset).
6. The service returns the asset as a dict; the router's `response_model=AssetDetail` turns it into JSON (money as numbers with 2 decimals).
7. Back in React, `onDone(updated)` replaces the page data with the response (no second request needed) and shows a green toast.

If any rule fails, `AppError` → `errors.py` handler → `{"error": {"code": "CONFLICT", "message": "...", "details": [...]}}` → the dialog shows the message.

---

## 3. Backend file by file

### `app/main.py`
Creates the FastAPI app, adds CORS (so the browser on port 5173 may call port 8000), registers the error handlers, includes the routers. Swagger at `/docs` is generated automatically from the routers and schemas.

### `app/config.py`
`Settings` reads `DATABASE_URL`, `CORS_ORIGINS`, `APP_TIMEZONE`, `JWT_SECRET`, `JWT_EXPIRE_MINUTES` from environment variables or the root `.env`. Nothing secret is in the code. `@lru_cache` makes it read once.

### `app/security.py` and `app/deps.py` (sign-in)
- `hash_password` / `verify_password`: PBKDF2-SHA256 with a random salt, 600,000 rounds, stored as `pbkdf2_sha256$rounds$salt$hash`. Compared with `hmac.compare_digest` so timing does not leak anything. For an unknown username we still hash once (`burn_time_for_unknown_user`), so the response time does not reveal which usernames exist.
- `create_access_token` / `decode_access_token`: a JWT (HS256, signed with `JWT_SECRET`) holding the user id (`sub`) and expiry (`exp`).
- `deps.py`: `get_current_user` reads the `Authorization: Bearer` header, checks the token, **loads the user from the database** and rejects inactive users (401). `require_admin` adds the role check (403). Routers use `dependencies=LOGIN` on the whole router and `dependencies=ADMIN` on each POST/PATCH/PUT.

### `app/database.py`
Creates the SQLAlchemy `engine` (connection pool) and `SessionLocal`. `get_db()` is a FastAPI *dependency*: it opens a session for each request and always closes it in `finally`.

### `app/models.py`
One class per table. They **map onto** tables created by `db/schema.sql`; they do not create tables. Relationships (`asset.assigned_employee`, `asset.assignments`, `subscription.renewals`) let us write `asset.assigned_employee.employee_name` instead of a manual join.

### `app/enums.py`
Allowed values (categories, statuses, billing cycles) as `str, Enum`. FastAPI rejects anything else with 422 and lists the options in Swagger. The same lists exist as CHECK constraints in `schema.sql`.

### `app/errors.py`
- `AppError` is what services raise. Helpers: `not_found()`, `conflict()`, `validation_error()`.
- Handlers turn `AppError`, FastAPI's own validation errors, 404s and database `IntegrityError` into the **same JSON shape**.
- Status codes: **404** unknown id, **409** duplicate or not allowed in the current state, **422** bad input.

### `app/schemas/`
Pydantic models.
- `*Create`: required fields + simple per-field rules (`gt=0`, max length, valid email, enum).
- `*Update`: all fields optional (PATCH = send only what changes). `extra="forbid"` rejects unknown fields so a typo like `purchase_prise` is an error, not silently ignored.
- `*Out` / `*Detail`: the response shape, including calculated fields.
- `common.py` has `Money`: Decimals are rounded to 2 places and sent as JSON numbers.

**Why cross-field rules are in the services, not the schemas:** "used ≤ total licenses" on a PATCH that only sends `used_licenses` needs the *current* `total_licenses` from the database. So `_check_rules` in `services/subscriptions.py` merges old + new values and checks them; the same function runs on create, so the rule lives in one place.

### `app/services/dates.py`
- `today_ist()`: today's date in Asia/Kolkata, independent of the server's time zone.
- `add_months(d, n, anchor_day)`: calendar-month arithmetic, clamping to the month's last day.
- `next_renewal_date(current, cycle, start)`: adds 1/3/6/12 months; if the current date was clamped (31 Jan → 28 Feb), goes back to the start day (→ 31 Mar).

### `app/services/finance.py`
Pure functions, no database, so they are easy to unit test: `monthly_equivalent`, `annual_equivalent`, `unused_licenses`, `license_utilization_pct`, `unused_license_monthly_cost`, `is_low_utilization`, `money` (round half-up to paise).

### `app/services/employees.py`, `assets.py`, `subscriptions.py`
CRUD + rules for each module. Look for:
- `_ensure_unique` / `_ensure_code_unique`: friendly 409 *before* the DB unique constraint fires.
- `assets._check_can_assign`, `assign_asset`, `unassign_asset`, and the status rules in `update_asset`.
- `subscriptions._check_rules`, `renew_subscription`.
- `to_out(...)`: turns a model into the response dict and adds calculated fields.
- List functions build the query step by step: start with `select(Asset)`, add `.where(...)` for each filter that was given, then `.order_by(...)`. `sort_by` is restricted to a whitelist (`SORTABLE`), so no user text ever becomes SQL.

### `app/services/dashboard.py`
- Asset numbers: SQL `COUNT(*) … GROUP BY asset_status`, `SUM(purchase_price)`.
- Subscription numbers: load the Active rows, then sum `finance.monthly_equivalent(...)` etc. in Python with `Decimal`. Reusing `finance.py` means the dashboard and the subscription list always agree.
- 30-day windows: `BETWEEN today AND today + 30` (both included).

### `app/services/export.py`, `budget.py`, `recommendations.py` (bonus)
- `export.py`: turns the same list the page shows into CSV using `csv.writer`. Column list = (header, function that picks the value). Formula-looking text gets a `'` in front (CSV injection).
- `budget.py`: spend for a month = monthly equivalent of Active subscriptions (same `finance.py` function as the dashboard) + purchase price of assets bought in that month. Status: over 100% → Over budget, 90%+ → Near limit.
- `recommendations.py`: one loop over Active subscriptions with plain `if` rules (0 used → cancel, under 50% → reduce, renewing in 30 days → review, monthly for a year → ask about yearly), then a group-by-category pass for overlaps. Only rules with a provable saving get an amount.

### `app/routers/`
Thin HTTP layer. Note `status_: ... = Query(None, alias="status")`: the URL uses `?status=` but `status` is also the name of FastAPI's status-code module we import, so the Python variable is `status_`.

### `tests/`
- `conftest.py` points the app at `TEST_DATABASE_URL`, runs `schema.sql` once, and reloads `seed.sql` **before every API test** so each test starts from the same data.
- `test_business_logic.py` tests the pure functions (marked `unit`, no DB reload).
- The API tests use FastAPI's `TestClient`, which calls the app in-process (no server needed).

---

## 4. Database (`db/schema.sql`, `db/seed.sql`)

Key points to mention:
- **Money is `NUMERIC(12,2)`**, never float (floats cannot represent 0.1 exactly).
- **Enums are `VARCHAR` + `CHECK`**: easy to extend with one `ALTER TABLE`.
- **Rules also in the DB**: price > 0, warranty ≥ purchase date, used ≤ total, renewal ≥ start, and the "Assigned iff employee set" rule. The API checks first (friendly messages); the DB guarantees it even for direct SQL.
- **Foreign key** `assets.assigned_employee_id → employees.id` with `ON DELETE RESTRICT`: you cannot delete an employee who still holds an asset.
- **Indexes** on the columns used in filters and sorts.
- **Trigger** `set_updated_at` keeps `updated_at` correct on every UPDATE.
- **History tables**: `asset_assignments` (with a *partial unique index* `WHERE unassigned_at IS NULL` = one open assignment per asset) and `subscription_renewals`.
- **Seed dates are relative**: `pg_temp.d(9)` = today in IST + 9 days, so the dashboard always shows upcoming renewals and warranties.

---

## 5. Frontend file by file

| File | What it does |
| --- | --- |
| `src/main.jsx` | Mounts React with the router, the toast provider and the auth provider |
| `src/App.jsx` | The routes, plus `/login`, `/budget`, `/users`. `RequireLogin` sends signed-out visitors to `/login`; `AdminOnly` keeps Viewers off create pages |
| `src/auth.jsx` | `useAuth()` → `{ user, isAdmin, login, logout }`. On load it checks a saved token with `GET /auth/me` |
| `src/api.js` | The only place that calls `fetch`. Base URL from `VITE_API_URL`. Adds the `Authorization` header, signs out on any 401, `api.download()` for CSV. Throws `ApiError` with `fieldErrors` |
| `src/components/AssetQr.jsx` | QR label (npm `qrcode`) linking to the asset page; print CSS prints only the label |
| `src/hooks/useFetch.js` | `{ data, loading, error, reload, setData }` for a URL; re-fetches when the URL changes; ignores late responses |
| `src/format.js` | `formatINR` (Indian grouping ₹1,20,000), `formatDate` (parses `YYYY-MM-DD` without time-zone shifts), `daysLabel` |
| `src/validation.js` | The same rules as the backend, for instant feedback. The server still checks everything |
| `src/components/ui.jsx` | Small shared pieces: `PageHeader`, `Loading`, `ErrorBanner`, `EmptyState`, `StatusBadge`, `Field`, `Modal`, `ConfirmDialog`, `UtilizationBar` |
| `src/components/Toast.jsx` | Success/error messages (React context) |
| `src/components/AssetForm.jsx`, `SubscriptionForm.jsx` | One form component each, reused for create **and** edit |
| `src/pages/*.jsx` | One file per page |
| `src/styles.css` | All styling; colours are CSS variables at the top |

Patterns worth pointing out:
- **Filters live in the URL** on the list pages (`useSearchParams`), so the dashboard can link to `/assets?status=Assigned`, and Back keeps your filters.
- **Search is debounced** (waits 300 ms after typing stops) to avoid a request per key press.
- **Forms**: `validate → setErrors → return if any`, then call the API; on failure the server's `fieldErrors` are shown under the matching inputs.
- **After a change** the page uses the API's response (`setData(updated)`) instead of reloading.

---

## 6. Questions you may be asked (and short answers)

**Why FastAPI over Flask?** Request validation and Swagger docs come built in from the type hints, so less code to write and keep in sync.

**Why validate in three places (browser, API, DB)?** Browser: instant feedback. API: the real gatekeeper (a client can be bypassed with curl). DB: guarantees integrity even if someone writes SQL directly or a future endpoint forgets a check.

**How do you stop two people assigning the same laptop at the same time?** `SELECT … FOR UPDATE` row lock in `assign_asset`, plus the DB rule that status is Assigned iff `assigned_employee_id` is set, plus a single `assigned_employee_id` column (one asset can only point to one employee), plus a partial unique index on open history rows.

**Why calendar months for renewal, and what happens on 31 Jan?** Billing is monthly, not "every 30 days". 31 Jan + 1 month = 28 Feb (last day). The next renewal returns to the 31st because we remember the start day.

**Why Decimal and NUMERIC?** Floats cannot store most decimal fractions exactly (0.1 + 0.2 ≠ 0.3). Money must add up to the paisa.

**Why round only at the end?** Rounding each item then summing can be off by a paisa or more. We sum exact values, then round once.

**How is IST handled?** `today_ist()` uses `zoneinfo("Asia/Kolkata")`, so a server in UTC still treats 00:30 IST as the new day. Seed data uses `now() AT TIME ZONE 'Asia/Kolkata'`.

**Why are cancelled subscriptions shown but not counted?** The brief says to exclude them from recurring expenses; they still exist as records. Every subscription has `counts_toward_expenses` so the UI can say so.

**Why check the role in the database instead of trusting the token?** A token lives for hours. If an Admin is demoted or a user is deactivated, the very next request should be refused. One primary-key lookup per request is cheap.

**Why hide buttons for Viewers if the API already blocks them?** The API is the real protection (a Viewer with curl still gets 403). Hiding buttons is just so Viewers do not click things that will fail.

**Why is the CSV download a fetch + blob and not a link?** A normal link cannot send the `Authorization` header. The backend also has to list `Content-Disposition` in CORS `expose_headers`, or the browser hides the file name from JavaScript.

**What would you add next?** Pagination, delete/archive endpoints, Alembic migrations, a nightly job that marks lapsed subscriptions Expired, login rate limiting and HttpOnly cookies, React component unit tests.

---

## 7. Making changes live (practice these)

**Add a new asset category, e.g. "Tablet"**
1. `db/schema.sql`: add `'Tablet'` to `ck_assets_category`. On an existing DB:
   `ALTER TABLE assets DROP CONSTRAINT ck_assets_category, ADD CONSTRAINT ck_assets_category CHECK (asset_category IN (..., 'Tablet'));`
2. `backend/app/enums.py`: add `TABLET = "Tablet"` to `AssetCategory`.
3. Nothing else: the frontend gets dropdown options from `GET /meta/options`, and the dashboard chart lists every enum value.

**Change the "within 30 days" window to 45**
Backend: `WINDOW_DAYS` in `services/dashboard.py` and `WARRANTY_ALERT_DAYS` in `services/assets.py`. Frontend: the `?days=30` in `pages/Dashboard.jsx` and labels. Update the expected numbers in `tests/test_dashboard_api.py`.

**Change the low-utilization threshold to 60%**
`LOW_UTILIZATION_THRESHOLD` in `services/finance.py`. Update the label text in the frontend and the threshold tests.

**Add a field, e.g. `location` on assets**
1. SQL: `ALTER TABLE assets ADD COLUMN location VARCHAR(80);` (and add it to `schema.sql`).
2. `models.py`: `location: Mapped[str | None] = mapped_column(String(80), nullable=True)`.
3. `schemas/asset.py`: add `location: Text(80) | None = None` to `AssetCreate` and `AssetUpdate`, and `location: str | None` to `AssetOut`.
4. `services/assets.py` → `to_out`: add `"location"` to the column list.
5. `components/AssetForm.jsx`: add it to `EMPTY` and add a `<Field>`; show it in `AssetDetail.jsx`.

**Add a delete endpoint for subscriptions**
Router: `@router.delete("/{subscription_id}", status_code=204, dependencies=ADMIN)`. Service: `get_subscription_or_404`, `db.delete(sub)`, `db.commit()`. History rows go too (`ON DELETE CASCADE`). For employees, deleting someone who holds an asset fails on the foreign key (`RESTRICT`): return 409 with a clear message instead.

**Add pagination to `GET /assets`**
Add `limit: int = Query(50, le=200)` and `offset: int = 0`; in the service do `q.limit(limit).offset(offset)`, and return the total from a `select(func.count()).select_from(...)` with the same filters.

**Add a CSV column**
In `services/export.py`, add a `(header, lambda r: r["field"])` pair to the right column list. The list endpoint and the export share the same service function, so nothing else changes.

**Add a third role, e.g. `Auditor`**
Add it to `UserRole` in `enums.py` and to the `CHECK` on `users.role` in `schema.sql`; write a dependency like `require_admin` in `deps.py` that allows the roles you want, and use it on the endpoints.

---

## 8. Running it

See the README. Short version:
```bash
# database (Docker)
docker run -d --name itam-pg -e POSTGRES_USER=itam -e POSTGRES_PASSWORD=secret -e POSTGRES_DB=itam -p 5432:5432 postgres:16-alpine
# backend
cd backend && python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt
python scripts/init_db.py          # tables + sample data
uvicorn app.main:app --reload      # http://127.0.0.1:8000/docs
python -m pytest                   # 136 backend tests
# frontend
cd frontend && npm install && npm run dev   # http://localhost:5173
npm run test:e2e                            # 16 Playwright E2E + a11y tests (requires running app)
```
