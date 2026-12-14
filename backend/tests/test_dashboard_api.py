"""Dashboard numbers checked against the known seed data (db/seed.sql)."""


def test_summary_matches_seed(client):
    s = client.get("/dashboard/summary").json()
    assert s["total_assets"] == 13
    assert s["assigned_assets"] == 5
    assert s["available_assets"] == 4
    assert s["under_maintenance_assets"] == 2
    assert s["total_asset_purchase_value"] == 831294.0
    assert s["active_subscriptions"] == 8
    # 10000 + 2000 + 10000 + 8500 + 7000 + 124.9167 + 800 + 3000
    assert s["monthly_subscription_expense"] == 41424.92
    assert s["annual_subscription_expense"] == 497099.0
    # Google +9, OpenAI +3, GitHub +25, domain +30 (boundary); Slack +12 is Cancelled
    assert s["subscriptions_renewing_30_days"] == 4
    # LAP-002, DSK-001, MOB-002, MON-002; OTH-001 is Retired
    assert s["warranties_expiring_30_days"] == 4
    assert s["total_unused_licenses"] == 42
    assert s["monthly_unused_license_cost"] == 12710.0


def test_cancelled_subscription_drops_out_of_expenses(client):
    before = client.get("/dashboard/summary").json()["monthly_subscription_expense"]
    gw = client.get("/subscriptions", params={"search": "Google Workspace"}).json()["items"][0]["id"]
    client.patch(f"/subscriptions/{gw}", json={"subscription_status": "Cancelled"})
    after = client.get("/dashboard/summary").json()
    assert round(before - after["monthly_subscription_expense"], 2) == 10000
    assert after["active_subscriptions"] == 7


def test_expenses_breakdown_adds_up(client):
    e = client.get("/dashboard/expenses").json()
    assert e["currency"] == "INR"
    assert round(sum(r["monthly_equivalent"] for r in e["by_category"]), 2) == e["total_monthly_equivalent"]
    providers = {r["service_provider"] for r in e["by_provider"]}
    assert "Slack" not in providers and "Atlassian" not in providers  # cancelled / expired


def test_upcoming_renewals(client):
    items = client.get("/dashboard/upcoming-renewals").json()["items"]
    assert [i["days_until_renewal"] for i in items] == [3, 9, 25, 30]
    assert all(i["subscription_status"] == "Active" for i in items)


def test_warranty_expiring_excludes_retired(client):
    codes = [a["asset_code"] for a in client.get("/dashboard/warranty-expiring").json()["items"]]
    assert codes == ["AST-MON-002", "AST-LAP-002", "AST-MOB-002", "AST-DSK-001"]
    assert "AST-OTH-001" not in codes


def test_assigning_changes_summary(client):
    lap = client.get("/assets", params={"search": "AST-LAP-003"}).json()["items"][0]["id"]
    client.post(f"/assets/{lap}/assign", json={"employee_id": 5})
    s = client.get("/dashboard/summary").json()
    assert s["assigned_assets"] == 6 and s["available_assets"] == 3


def test_asset_distribution(client):
    d = client.get("/dashboard/asset-distribution").json()
    assert sum(c["count"] for c in d["by_category"]) == 13
    assert {s["status"]: s["count"] for s in d["by_status"]} == {
        "Available": 4, "Assigned": 5, "Under Maintenance": 2, "Retired": 2}
