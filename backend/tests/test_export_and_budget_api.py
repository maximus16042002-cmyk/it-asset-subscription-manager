"""CSV export, monthly budget and cost recommendations."""
import csv
import io

import pytest

from app.services.dates import add_months, today_ist
from app.services.export import _cell

TODAY = today_ist()
THIS_MONTH = f"{TODAY:%Y-%m}"


def read_csv(r):
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert r.headers["content-disposition"].startswith("attachment;")
    text = r.content.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))


# ------------------------------------------------------------ CSV
def test_asset_export_matches_list_and_filters(client):
    rows = read_csv(client.get("/assets/export"))
    assert len(rows) == client.get("/assets").json()["count"]
    assigned = read_csv(client.get("/assets/export", params={"status": "Assigned"}))
    assert assigned and all(r["Status"] == "Assigned" for r in assigned)
    assert all(r["Assigned Employee ID"].startswith("EMP") for r in assigned)
    first = rows[0]
    assert first["Asset ID"] and "." in first["Purchase Price (INR)"]


def test_subscription_and_employee_exports(client):
    subs = read_csv(client.get("/subscriptions/export", params={"status": "Active"}))
    assert subs and all(r["Status"] == "Active" for r in subs)
    assert {"Monthly Equivalent (INR)", "Utilization %", "Auto Renewal"} <= set(subs[0])
    emps = read_csv(client.get("/employees/export"))
    assert len(emps) == client.get("/employees").json()["count"]


def test_formula_cells_are_neutralised(client):
    client.patch("/assets/1", json={"notes": "=HYPERLINK(\"http://evil\")"})
    rows = read_csv(client.get("/assets/export"))
    note = next(r["Notes"] for r in rows if r["Notes"].startswith("'="))
    assert note == "'=HYPERLINK(\"http://evil\")"


@pytest.mark.unit
def test_cell_formatting():
    from datetime import date
    from decimal import Decimal
    assert _cell(Decimal("10")) == "10.00"
    assert _cell(True) == "Yes" and _cell(None) == ""
    assert _cell(date(2027, 1, 5)) == "2027-01-05"
    assert _cell("-1+2") == "'-1+2" and _cell(-5) == -5   # numbers are left alone


# ------------------------------------------------------------ budget
def test_budget_report_for_current_month(client):
    r = client.get("/budget")
    assert r.status_code == 200
    b = r.json()
    assert b["month"] == THIS_MONTH and b["budget"] == 150000.0
    summary = client.get("/dashboard/summary").json()
    assert b["subscription_spend"] == summary["monthly_subscription_expense"]
    assert b["total_spend"] == pytest.approx(b["subscription_spend"] + b["asset_purchases"], abs=0.01)
    assert b["remaining"] == pytest.approx(b["budget"] - b["total_spend"], abs=0.01)
    assert b["status"] in ("Under budget", "Near limit", "Over budget")
    assert len(b["history"]) == 6 and b["history"][-1]["month"] == THIS_MONTH


def test_budget_month_without_budget(client):
    month = add_months(TODAY.replace(day=1), -5)
    b = client.get("/budget", params={"month": f"{month:%Y-%m}"}).json()
    assert b["budget"] is None and b["status"] == "No budget set" and b["remaining"] is None


def test_set_budget_and_status_changes(client):
    month = add_months(TODAY.replace(day=1), 1)
    key = f"{month:%Y-%m}"
    r = client.put(f"/budget/{key}", json={"amount": 1, "notes": "tiny"})
    assert r.status_code == 200 and r.json()["month"] == key
    assert client.get("/budget", params={"month": key}).json()["status"] == "Over budget"
    client.put(f"/budget/{key}", json={"amount": 99999999})
    assert client.get("/budget", params={"month": key}).json()["status"] == "Under budget"
    months = [m["month"] for m in client.get("/budget/months").json()["items"]]
    assert key in months and months == sorted(months, reverse=True)


def test_asset_bought_this_month_counts_toward_budget(client):
    before = client.get("/budget").json()
    client.post("/assets", json={
        "asset_code": "AST-BUD-1", "asset_name": "Dock", "asset_category": "Accessories", "brand": "Dell",
        "model": "WD19", "serial_number": "SN-BUD-1", "purchase_date": str(TODAY), "purchase_price": 12000,
        "warranty_expiry_date": str(TODAY)})
    after = client.get("/budget").json()
    assert after["asset_purchases"] == pytest.approx(before["asset_purchases"] + 12000)
    assert after["asset_purchase_count"] == before["asset_purchase_count"] + 1


@pytest.mark.parametrize("path, body", [
    ("/budget/2026-13", {"amount": 10}),
    ("/budget/26-01", {"amount": 10}),
    ("/budget/2027-01", {"amount": 0}),
    ("/budget/2027-01", {"amount": -5}),
    ("/budget/1999-01", {"amount": 10}),
])
def test_budget_validation(client, path, body):
    assert client.put(path, json=body).status_code == 422


# ------------------------------------------------------------ recommendations
def test_recommendations_flag_low_utilisation_with_savings(client):
    r = client.get("/dashboard/recommendations").json()
    by_type = {}
    for item in r["items"]:
        by_type.setdefault(item["type"], []).append(item)
    titles = " | ".join(i["title"] for i in by_type["reduce_licenses"])
    assert "OpenAI API Credits" in titles          # 3 of 10 used in the seed data
    openai = next(i for i in by_type["reduce_licenses"] if "OpenAI" in i["title"])
    assert openai["estimated_monthly_saving"] == pytest.approx(8500 * 7 / 10, abs=0.01)
    # renews in 3 days in the seed data -> also a "review before renewal"
    assert any("OpenAI" in i["title"] for i in by_type["review_before_renewal"])
    assert r["total_estimated_annual_saving"] == pytest.approx(r["total_estimated_monthly_saving"] * 12, abs=0.05)
    severities = [i["severity"] for i in r["items"]]
    assert severities == sorted(severities, key=["high", "medium", "low"].index)


def test_unused_subscription_is_suggested_for_cancellation(client):
    sub = next(s for s in client.get("/subscriptions", params={"status": "Active"}).json()["items"]
               if s["used_licenses"] > 0 and s["total_licenses"] > 1)
    client.patch(f"/subscriptions/{sub['id']}", json={"used_licenses": 0})
    items = client.get("/dashboard/recommendations").json()["items"]
    cancel = [i for i in items if i["type"] == "cancel_unused" and sub["id"] in i["subscription_ids"]]
    assert cancel and cancel[0]["estimated_monthly_saving"] == pytest.approx(sub["monthly_equivalent_cost"], abs=0.01)


def test_cancelled_subscriptions_are_ignored(client):
    items = client.get("/dashboard/recommendations").json()["items"]
    assert not any("Slack" in i["title"] for i in items)   # Slack Pro is Cancelled in the seed
