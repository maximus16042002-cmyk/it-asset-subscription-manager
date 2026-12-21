SET client_min_messages = warning;  -- hide "table does not exist, skipping" notices

-- =====================================================================
-- Smart IT Asset & Subscription Management System - PostgreSQL schema
-- =====================================================================
-- Run with:   psql "$DATABASE_URL" -f db/schema.sql
-- Re-running this file drops and recreates every table (dev convenience).
--
-- Design notes
--  * Enum-like columns are VARCHAR + CHECK constraints instead of native
--    PostgreSQL ENUM types: adding a new category later is a one-line
--    ALTER of the constraint, no ALTER TYPE dance.
--  * Money is NUMERIC(12,2) (exact decimal, never FLOAT).
--  * Business rules that can be expressed on a single row are enforced
--    here as CHECK constraints too, so bad data cannot get in even if it
--    bypasses the API (defence in depth). The API validates first so the
--    user gets a friendly message.
--  * updated_at is maintained by a trigger, so it is correct no matter
--    who writes to the table.
--  * Two extra tables keep history (bonus features):
--      asset_assignments       - who had which asset, from when to when
--      subscription_renewals   - every renewal action and the dates it moved
--  * users             - people who can sign in (Admin = full access,
--                        Viewer = read only). Passwords are stored only as
--                        salted PBKDF2-SHA256 hashes.
--  * monthly_budgets   - the technology budget set for each month
-- =====================================================================

DROP TABLE IF EXISTS monthly_budgets CASCADE;
DROP TABLE IF EXISTS users CASCADE;
DROP TABLE IF EXISTS subscription_renewals CASCADE;
DROP TABLE IF EXISTS asset_assignments CASCADE;
DROP TABLE IF EXISTS subscriptions CASCADE;
DROP TABLE IF EXISTS assets CASCADE;
DROP TABLE IF EXISTS employees CASCADE;
DROP FUNCTION IF EXISTS set_updated_at() CASCADE;

-- Keeps updated_at current on every UPDATE.
CREATE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ---------------------------------------------------------------------
-- employees
-- ---------------------------------------------------------------------
CREATE TABLE employees (
    id                 SERIAL PRIMARY KEY,
    employee_id        VARCHAR(20)  NOT NULL,
    employee_name      VARCHAR(100) NOT NULL,
    email              VARCHAR(255) NOT NULL,
    department         VARCHAR(60)  NOT NULL,
    employment_status  VARCHAR(10)  NOT NULL DEFAULT 'Active',
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),

    CONSTRAINT uq_employees_email UNIQUE (email),
    CONSTRAINT ck_employees_status CHECK (employment_status IN ('Active', 'Inactive')),
    -- the API stores emails in lower case; this keeps uniqueness case-insensitive
    CONSTRAINT ck_employees_email_lower CHECK (email = lower(email))
);

CREATE UNIQUE INDEX uq_employees_employee_id ON employees (upper(employee_id));
CREATE INDEX ix_employees_department ON employees (department);
CREATE INDEX ix_employees_status ON employees (employment_status);

CREATE TRIGGER trg_employees_updated_at
    BEFORE UPDATE ON employees
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------
-- assets
-- ---------------------------------------------------------------------
CREATE TABLE assets (
    id                    SERIAL PRIMARY KEY,
    asset_code            VARCHAR(30)   NOT NULL,          -- the human "Asset ID", e.g. AST-LAP-001
    asset_name            VARCHAR(120)  NOT NULL,
    asset_category        VARCHAR(30)   NOT NULL,
    brand                 VARCHAR(60)   NOT NULL,
    model                 VARCHAR(80)   NOT NULL,
    serial_number         VARCHAR(80)   NOT NULL,
    purchase_date         DATE          NOT NULL,
    purchase_price        NUMERIC(12,2) NOT NULL,
    warranty_expiry_date  DATE          NOT NULL,
    asset_status          VARCHAR(20)   NOT NULL DEFAULT 'Available',
    assigned_employee_id  INTEGER       NULL
        REFERENCES employees (id) ON DELETE RESTRICT,
    notes                 TEXT          NULL,
    created_at            TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ   NOT NULL DEFAULT now(),

    CONSTRAINT ck_assets_category CHECK (asset_category IN (
        'Laptop', 'Desktop', 'Mobile Phone', 'Monitor',
        'Networking Equipment', 'Accessories', 'Other')),
    CONSTRAINT ck_assets_status CHECK (asset_status IN (
        'Available', 'Assigned', 'Under Maintenance', 'Retired')),
    CONSTRAINT ck_assets_price_positive CHECK (purchase_price > 0),
    CONSTRAINT ck_assets_warranty_after_purchase CHECK (warranty_expiry_date >= purchase_date),
    -- An asset has an employee if and only if its status is 'Assigned'.
    -- Because assigned_employee_id is a single column, one asset can never
    -- belong to two employees at the same time.
    CONSTRAINT ck_assets_assignment_consistent CHECK (
        (asset_status = 'Assigned') = (assigned_employee_id IS NOT NULL))
);

CREATE UNIQUE INDEX uq_assets_asset_code ON assets (upper(asset_code));
CREATE INDEX ix_assets_category ON assets (asset_category);
CREATE INDEX ix_assets_status ON assets (asset_status);
CREATE INDEX ix_assets_assigned_employee ON assets (assigned_employee_id);
CREATE INDEX ix_assets_warranty_expiry ON assets (warranty_expiry_date);
CREATE INDEX ix_assets_serial_number ON assets (serial_number);

CREATE TRIGGER trg_assets_updated_at
    BEFORE UPDATE ON assets
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------
-- subscriptions
-- ---------------------------------------------------------------------
CREATE TABLE subscriptions (
    id                       SERIAL PRIMARY KEY,
    subscription_name        VARCHAR(120)  NOT NULL,
    service_provider         VARCHAR(100)  NOT NULL,
    subscription_category    VARCHAR(40)   NOT NULL,
    subscription_cost        NUMERIC(12,2) NOT NULL,       -- INR, per billing cycle
    billing_cycle            VARCHAR(15)   NOT NULL,
    subscription_start_date  DATE          NOT NULL,
    next_renewal_date        DATE          NOT NULL,
    total_licenses           INTEGER       NOT NULL,
    used_licenses            INTEGER       NOT NULL DEFAULT 0,
    subscription_status      VARCHAR(10)   NOT NULL DEFAULT 'Active',
    auto_renewal             BOOLEAN       NOT NULL DEFAULT FALSE,
    notes                    TEXT          NULL,
    created_at               TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ   NOT NULL DEFAULT now(),

    CONSTRAINT ck_subscriptions_category CHECK (subscription_category IN (
        'Productivity Software', 'Cloud Infrastructure', 'Artificial Intelligence',
        'Developer Tools', 'Security', 'Domain and Hosting', 'Communication', 'Other')),
    CONSTRAINT ck_subscriptions_billing_cycle CHECK (billing_cycle IN (
        'Monthly', 'Quarterly', 'Half-Yearly', 'Yearly')),
    CONSTRAINT ck_subscriptions_status CHECK (subscription_status IN (
        'Active', 'Expired', 'Cancelled')),
    CONSTRAINT ck_subscriptions_cost_positive CHECK (subscription_cost > 0),
    CONSTRAINT ck_subscriptions_licenses_positive CHECK (total_licenses > 0),
    CONSTRAINT ck_subscriptions_used_licenses_range CHECK (
        used_licenses >= 0 AND used_licenses <= total_licenses),
    CONSTRAINT ck_subscriptions_renewal_after_start CHECK (
        next_renewal_date >= subscription_start_date)
);

CREATE INDEX ix_subscriptions_status ON subscriptions (subscription_status);
CREATE INDEX ix_subscriptions_billing_cycle ON subscriptions (billing_cycle);
CREATE INDEX ix_subscriptions_category ON subscriptions (subscription_category);
CREATE INDEX ix_subscriptions_next_renewal ON subscriptions (next_renewal_date);

CREATE TRIGGER trg_subscriptions_updated_at
    BEFORE UPDATE ON subscriptions
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------
-- asset_assignments  (history; bonus feature)
-- One row per assignment. unassigned_at IS NULL means "still assigned".
-- ---------------------------------------------------------------------
CREATE TABLE asset_assignments (
    id             SERIAL PRIMARY KEY,
    asset_id       INTEGER     NOT NULL REFERENCES assets (id) ON DELETE CASCADE,
    employee_id    INTEGER     NOT NULL REFERENCES employees (id) ON DELETE RESTRICT,
    assigned_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    unassigned_at  TIMESTAMPTZ NULL,

    CONSTRAINT ck_asset_assignments_dates CHECK (
        unassigned_at IS NULL OR unassigned_at >= assigned_at)
);

-- At most one open assignment per asset (second guard against double assignment).
CREATE UNIQUE INDEX uq_asset_assignments_one_open
    ON asset_assignments (asset_id) WHERE unassigned_at IS NULL;
CREATE INDEX ix_asset_assignments_employee ON asset_assignments (employee_id);

-- ---------------------------------------------------------------------
-- subscription_renewals  (history; bonus feature)
-- ---------------------------------------------------------------------
CREATE TABLE subscription_renewals (
    id                     SERIAL PRIMARY KEY,
    subscription_id        INTEGER       NOT NULL REFERENCES subscriptions (id) ON DELETE CASCADE,
    previous_renewal_date  DATE          NOT NULL,
    new_renewal_date       DATE          NOT NULL,
    billing_cycle          VARCHAR(15)   NOT NULL,
    cost_at_renewal        NUMERIC(12,2) NOT NULL,
    renewed_at             TIMESTAMPTZ   NOT NULL DEFAULT now(),

    CONSTRAINT ck_subscription_renewals_dates CHECK (new_renewal_date > previous_renewal_date)
);

CREATE INDEX ix_subscription_renewals_subscription ON subscription_renewals (subscription_id);

-- ---------------------------------------------------------------------
-- users  (login + role-based access; bonus feature)
-- ---------------------------------------------------------------------
CREATE TABLE users (
    id             SERIAL PRIMARY KEY,
    username       VARCHAR(40)  NOT NULL,
    full_name      VARCHAR(100) NOT NULL,
    password_hash  VARCHAR(200) NOT NULL,
    role           VARCHAR(10)  NOT NULL DEFAULT 'Viewer',
    is_active      BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),

    CONSTRAINT uq_users_username UNIQUE (username),
    CONSTRAINT ck_users_role CHECK (role IN ('Admin', 'Viewer')),
    -- usernames are stored in lower case, so uniqueness is case-insensitive
    CONSTRAINT ck_users_username_lower CHECK (username = lower(username))
);

CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------
-- monthly_budgets  (technology budget per month; bonus feature)
-- budget_month is always the first day of the month, e.g. 2026-12-01.
-- ---------------------------------------------------------------------
CREATE TABLE monthly_budgets (
    budget_month  DATE          PRIMARY KEY,
    amount        NUMERIC(12,2) NOT NULL,
    notes         TEXT          NULL,
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ   NOT NULL DEFAULT now(),

    CONSTRAINT ck_monthly_budgets_first_day CHECK (EXTRACT(DAY FROM budget_month) = 1),
    CONSTRAINT ck_monthly_budgets_amount CHECK (amount > 0)
);

CREATE TRIGGER trg_monthly_budgets_updated_at
    BEFORE UPDATE ON monthly_budgets
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
