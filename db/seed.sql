-- =====================================================================
-- Sample data for the Smart IT Asset & Subscription Management System
-- =====================================================================
-- Run AFTER schema.sql:   psql "$DATABASE_URL" -f db/seed.sql
--
-- All people, serial numbers and costs here are fictional / illustrative.
--
-- Dates are written relative to "today in IST" so the dashboard always
-- has something to show (renewals and warranty expiries inside the next
-- 30 days) no matter when the evaluator loads this file.
-- pg_temp.d(n) = today's date in Asia/Kolkata + n days. It is a temporary
-- function: it disappears when this psql session ends.
-- =====================================================================

CREATE FUNCTION pg_temp.d(n integer) RETURNS date AS $$
    SELECT ((now() AT TIME ZONE 'Asia/Kolkata')::date + n);
$$ LANGUAGE sql STABLE;

-- Re-runnable: wipe existing rows and reset the id sequences.
TRUNCATE monthly_budgets, users, subscription_renewals, asset_assignments, subscriptions, assets, employees
    RESTART IDENTITY CASCADE;

-- ---------------------------------------------------------------------
-- Employees (6): five Active, one Inactive (cannot receive new assets)
-- ---------------------------------------------------------------------
INSERT INTO employees (employee_id, employee_name, email, department, employment_status) VALUES
    ('EMP001', 'Aarav Menon',          'aarav.menon@example.com',          'Engineering',     'Active'),
    ('EMP002', 'Priya Raghavan',       'priya.raghavan@example.com',       'Engineering',     'Active'),
    ('EMP003', 'Karthik Subramanian',  'karthik.subramanian@example.com',  'Sales',           'Active'),
    ('EMP004', 'Divya Nair',           'divya.nair@example.com',           'Finance',         'Active'),
    ('EMP005', 'Rahul Iyer',           'rahul.iyer@example.com',           'Operations',      'Active'),
    ('EMP006', 'Sneha Krishnan',       'sneha.krishnan@example.com',       'Human Resources', 'Inactive');

-- ---------------------------------------------------------------------
-- Assets (13): all 7 categories, all 4 statuses.
-- Warranty expiring within 30 days (non-retired): LAP-002, DSK-001,
-- MOB-002, MON-002.  OTH-001 also expires soon but is Retired, so the
-- dashboard must NOT list it (edge case).
-- ---------------------------------------------------------------------
INSERT INTO assets (asset_code, asset_name, asset_category, brand, model, serial_number,
                    purchase_date, purchase_price, warranty_expiry_date, asset_status,
                    assigned_employee_id, notes) VALUES
    ('AST-LAP-001', 'MacBook Pro 14',          'Laptop',               'Apple',    'MacBook Pro 14 M3 Pro', 'C02XK1ABMD6T',
        pg_temp.d(-400),  189900.00, pg_temp.d(330),  'Assigned',
        (SELECT id FROM employees WHERE employee_id = 'EMP001'), 'Primary dev machine'),
    ('AST-LAP-002', 'ThinkPad T14',            'Laptop',               'Lenovo',   'ThinkPad T14 Gen 4',    'PF4KX92M',
        pg_temp.d(-718),   98500.00, pg_temp.d(12),   'Assigned',
        (SELECT id FROM employees WHERE employee_id = 'EMP002'), 'Warranty ends soon - consider extended cover'),
    ('AST-LAP-003', 'Latitude 5440',           'Laptop',               'Dell',     'Latitude 5440',         '7HQ2LV3',
        pg_temp.d(-200),   76000.00, pg_temp.d(895),  'Available',  NULL, 'Returned by EMP006 on exit'),
    ('AST-LAP-004', 'EliteBook 840',           'Laptop',               'HP',       'EliteBook 840 G8',      '5CG1234XYZ',
        pg_temp.d(-1500),  84000.00, pg_temp.d(-405), 'Retired',    NULL, 'Battery swollen, written off'),
    ('AST-DSK-001', 'OptiPlex Desktop',        'Desktop',              'Dell',     'OptiPlex 7010',         'J8RT5Q2',
        pg_temp.d(-1070),  62000.00, pg_temp.d(25),   'Under Maintenance', NULL, 'PSU replacement in progress'),
    ('AST-MOB-001', 'iPhone 15',               'Mobile Phone',         'Apple',    'iPhone 15 128GB',       'F2LZQ7XHN72J',
        pg_temp.d(-300),   79900.00, pg_temp.d(65),   'Assigned',
        (SELECT id FROM employees WHERE employee_id = 'EMP003'), 'Sales team phone'),
    ('AST-MOB-002', 'Galaxy S23',              'Mobile Phone',         'Samsung',  'Galaxy S23 256GB',      'R5CW30ABCDE',
        pg_temp.d(-710),   64999.00, pg_temp.d(20),   'Available',  NULL, NULL),
    ('AST-MON-001', 'UltraSharp 27 4K',        'Monitor',              'Dell',     'U2723QE',               'CN0V8K3J74',
        pg_temp.d(-500),   52000.00, pg_temp.d(595),  'Assigned',
        (SELECT id FROM employees WHERE employee_id = 'EMP001'), NULL),
    ('AST-MON-002', 'LG 27 inch UHD',          'Monitor',              'LG',       '27UL550-W',             '312NTAB4K901',
        pg_temp.d(-360),   24500.00, pg_temp.d(5),    'Available',  NULL, NULL),
    ('AST-NET-001', 'Office Core Switch',      'Networking Equipment', 'Cisco',    'Catalyst 1000-24T',     'FOC2419X0AB',
        pg_temp.d(-900),   48000.00, pg_temp.d(560),  'Available',  NULL, 'Spare unit in server room'),
    ('AST-NET-002', 'Wi-Fi Access Point',      'Networking Equipment', 'Ubiquiti', 'UniFi U6 Pro',          'E063DA9F21C4',
        pg_temp.d(-250),   17500.00, pg_temp.d(480),  'Under Maintenance', NULL, 'Firmware issue, RMA raised'),
    ('AST-ACC-001', 'Wireless Keyboard Combo', 'Accessories',          'Logitech', 'MX Keys + MX Master 3S', '2214LZ0R8K',
        pg_temp.d(-120),   12995.00, pg_temp.d(245),  'Assigned',
        (SELECT id FROM employees WHERE employee_id = 'EMP004'), NULL),
    ('AST-OTH-001', 'Office Printer',          'Other',                'Epson',    'EcoTank L6270',         'X5DY004512',
        pg_temp.d(-800),   21000.00, pg_temp.d(18),   'Retired',    NULL, 'Replaced; warranty still running but asset retired');

-- Assignment history: an open row for every currently assigned asset,
-- plus one closed row (LAP-003 was used by EMP006 before they left).
INSERT INTO asset_assignments (asset_id, employee_id, assigned_at, unassigned_at)
SELECT a.id, a.assigned_employee_id,
       ((a.purchase_date + 2) + TIME '10:30') AT TIME ZONE 'Asia/Kolkata', NULL
FROM assets a
WHERE a.assigned_employee_id IS NOT NULL;

INSERT INTO asset_assignments (asset_id, employee_id, assigned_at, unassigned_at) VALUES (
    (SELECT id FROM assets WHERE asset_code = 'AST-LAP-003'),
    (SELECT id FROM employees WHERE employee_id = 'EMP006'),
    (pg_temp.d(-198) + TIME '11:00') AT TIME ZONE 'Asia/Kolkata',
    (pg_temp.d(-30) + TIME '16:00') AT TIME ZONE 'Asia/Kolkata');

-- ---------------------------------------------------------------------
-- Subscriptions (10): all 4 billing cycles, all 3 statuses.
-- Active + renewing within 30 days: Google Workspace (+9), OpenAI (+3),
-- GitHub (+25) and the domain (+30, boundary case).
-- Slack is Cancelled with a renewal in 12 days -> must be excluded.
-- Low utilisation (< 50%): OpenAI 30%, Zoho 40%, Bitwarden 30%.
-- The first three rows mirror the worked example in the brief
-- (10,000 monthly / 24,000 yearly / 30,000 quarterly).
-- ---------------------------------------------------------------------
INSERT INTO subscriptions (subscription_name, service_provider, subscription_category,
                           subscription_cost, billing_cycle, subscription_start_date,
                           next_renewal_date, total_licenses, used_licenses,
                           subscription_status, auto_renewal, notes) VALUES
    ('Google Workspace Business Standard', 'Google', 'Productivity Software',
        10000.00, 'Monthly',     pg_temp.d(-500), pg_temp.d(9),   25, 22, 'Active',    TRUE,  'Company email and docs'),
    ('GitHub Team', 'GitHub', 'Developer Tools',
        24000.00, 'Yearly',      pg_temp.d(-340), pg_temp.d(25),  15,  9, 'Active',    TRUE,  NULL),
    ('AWS Cloud Hosting', 'Amazon Web Services', 'Cloud Infrastructure',
        30000.00, 'Quarterly',   pg_temp.d(-600), pg_temp.d(40),   1,  1, 'Active',    TRUE,  'Reserved capacity, billed quarterly'),
    ('OpenAI API Credits', 'OpenAI', 'Artificial Intelligence',
         8500.00, 'Monthly',     pg_temp.d(-150), pg_temp.d(3),   10,  3, 'Active',    FALSE, 'Only 3 teams use the API keys so far'),
    ('Zoho CRM Professional', 'Zoho', 'Other',
        42000.00, 'Half-Yearly', pg_temp.d(-200), pg_temp.d(165), 20,  8, 'Active',    FALSE, 'CRM for sales team'),
    ('Company Domain (example-tech.in)', 'GoDaddy', 'Domain and Hosting',
         1499.00, 'Yearly',      pg_temp.d(-700), pg_temp.d(30),   1,  1, 'Active',    TRUE,  'Renews exactly 30 days out (boundary case)'),
    ('Slack Pro', 'Slack', 'Communication',
         6300.00, 'Monthly',     pg_temp.d(-420), pg_temp.d(12),  30, 12, 'Cancelled', FALSE, 'Moved to Google Chat; excluded from expenses'),
    ('Jira Software Standard', 'Atlassian', 'Developer Tools',
        13500.00, 'Quarterly',   pg_temp.d(-450), pg_temp.d(-20), 20, 18, 'Expired',   FALSE, 'Lapsed; evaluating renewal'),
    ('Bitwarden Teams', 'Bitwarden', 'Security',
         9600.00, 'Yearly',      pg_temp.d(-120), pg_temp.d(245), 20,  6, 'Active',    TRUE,  'Password manager rollout in progress'),
    ('Notion Plus', 'Notion Labs', 'Productivity Software',
        18000.00, 'Half-Yearly', pg_temp.d(-90),  pg_temp.d(92),  12, 12, 'Active',    TRUE,  NULL);

-- Renewal history: Google Workspace was renewed once, one month ago.
INSERT INTO subscription_renewals (subscription_id, previous_renewal_date, new_renewal_date,
                                   billing_cycle, cost_at_renewal, renewed_at)
SELECT s.id,
       (s.next_renewal_date - INTERVAL '1 month')::date,
       s.next_renewal_date,
       s.billing_cycle,
       s.subscription_cost,
       ((s.next_renewal_date - INTERVAL '1 month')::date + TIME '09:15') AT TIME ZONE 'Asia/Kolkata'
FROM subscriptions s
WHERE s.subscription_name = 'Google Workspace Business Standard';

-- ---------------------------------------------------------------------
-- Users (demo logins; passwords are stored only as PBKDF2 hashes)
--   admin  / Admin@2026   -> Admin  (can create and change everything)
--   viewer / Viewer@2026  -> Viewer (read only)
-- Change these passwords (Users page) before using the app for real data.
-- ---------------------------------------------------------------------
INSERT INTO users (username, full_name, password_hash, role) VALUES
    ('admin',  'IT Admin',      'pbkdf2_sha256$600000$1R3Xj+yu/dRnlit6p8zieg==$coQmzPR/q8dh1gX9Cllwe5uiFvlh9dcHMIL76Lvcjug=', 'Admin'),
    ('viewer', 'Finance Viewer', 'pbkdf2_sha256$600000$U+zdJe/Bx/rsBAcyYH7Qsw==$5E2MjGtpmKEB9TJZWYfRdFXzAJzB6B9djwOc9TFX6DA=', 'Viewer');

-- ---------------------------------------------------------------------
-- Monthly technology budgets: this month and the two before it (IST).
-- ---------------------------------------------------------------------
INSERT INTO monthly_budgets (budget_month, amount, notes) VALUES
    (date_trunc('month', pg_temp.d(0))::date,                         150000.00, 'Covers year-end software renewals'),
    ((date_trunc('month', pg_temp.d(0)) - INTERVAL '1 month')::date,  120000.00, NULL),
    ((date_trunc('month', pg_temp.d(0)) - INTERVAL '2 months')::date, 120000.00, NULL);
