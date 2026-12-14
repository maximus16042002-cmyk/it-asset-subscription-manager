from datetime import date, timedelta

from app.services.dates import today_ist

TODAY = today_ist()


def new_sub(**overrides):
    body = {
        "subscription_name": "Figma Professional", "service_provider": "Figma",
        "subscription_category": "Productivity Software", "subscription_cost": 9000,
        "billing_cycle": "Quarterly", "subscription_start_date": str(TODAY - timedelta(days=5)),
        "next_renewal_date": str(TODAY + timedelta(days=85)), "total_licenses": 10, "used_licenses": 4,
        "auto_renewal": True,
    }
    body.update(overrides)
    return body


def sub_id(client, name):
    return client.get("/subscriptions", params={"search": name}).json()["items"][0]["id"]


def test_create_subscription_with_calculations(client):
    r = client.post("/subscriptions", json=new_sub())
    assert r.status_code == 201
    b = r.json()
    assert b["subscription_status"] == "Active"
    assert b["monthly_equivalent_cost"] == 3000
    assert b["annual_equivalent_cost"] == 36000
    assert b["license_utilization_pct"] == 40
    assert b["low_utilization"] is True
    assert b["unused_license_monthly_cost"] == 1800  # 3000 * 6/10


def test_create_validation_rules(client):
    assert client.post("/subscriptions", json=new_sub(subscription_cost=0)).status_code == 422
    assert client.post("/subscriptions", json=new_sub(total_licenses=0)).status_code == 422

    r = client.post("/subscriptions", json=new_sub(used_licenses=11))
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "used_licenses"

    r = client.post("/subscriptions", json=new_sub(next_renewal_date=str(TODAY - timedelta(days=30))))
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "next_renewal_date"

    assert client.post("/subscriptions", json=new_sub(billing_cycle="Weekly")).status_code == 422


def test_filters_from_brief_example(client):
    r = client.get("/subscriptions", params={"status": "Active", "billing_cycle": "Monthly"})
    names = {s["subscription_name"] for s in r.json()["items"]}
    assert names == {"Google Workspace Business Standard", "OpenAI API Credits"}  # Slack is Cancelled


def test_low_utilization_filter(client):
    r = client.get("/subscriptions", params={"low_utilization": "true"})
    assert all(s["license_utilization_pct"] < 50 for s in r.json()["items"])
    assert r.json()["count"] >= 3


def test_patch_updates_fields(client):
    sid = sub_id(client, "GitHub")
    r = client.patch(f"/subscriptions/{sid}", json={"used_licenses": 15, "auto_renewal": False,
                                                   "subscription_cost": 30000})
    assert r.status_code == 200
    b = r.json()
    assert b["used_licenses"] == 15 and b["auto_renewal"] is False
    assert b["monthly_equivalent_cost"] == 2500


def test_patch_checks_rules_against_existing_values(client):
    sid = sub_id(client, "GitHub")  # 15 licences
    r = client.patch(f"/subscriptions/{sid}", json={"used_licenses": 16})
    assert r.status_code == 422
    r = client.patch(f"/subscriptions/{sid}", json={"total_licenses": 5})  # 9 already used
    assert r.status_code == 422


def test_renew_moves_date_by_calendar_month(client):
    sid = client.post("/subscriptions", json=new_sub(
        billing_cycle="Monthly", subscription_start_date="2026-01-31", next_renewal_date="2027-01-31")).json()["id"]
    r = client.post(f"/subscriptions/{sid}/renew")
    assert r.status_code == 200
    assert r.json()["subscription"]["next_renewal_date"] == "2027-02-28"
    r = client.post(f"/subscriptions/{sid}/renew")
    assert r.json()["subscription"]["next_renewal_date"] == "2027-03-31"  # back to the 31st
    history = client.get(f"/subscriptions/{sid}").json()["renewal_history"]
    assert len(history) == 2


def test_renew_quarterly(client):
    sid = client.post("/subscriptions", json=new_sub(
        subscription_start_date="2026-10-15", next_renewal_date="2027-01-15")).json()["id"]
    r = client.post(f"/subscriptions/{sid}/renew")
    assert r.json()["renewal"]["previous_renewal_date"] == "2027-01-15"
    assert r.json()["renewal"]["new_renewal_date"] == "2027-04-15"


def test_only_active_can_be_renewed(client):
    for name in ("Slack", "Jira"):  # Cancelled, Expired
        r = client.post(f"/subscriptions/{sub_id(client, name)}/renew")
        assert r.status_code == 409


def test_unknown_subscription_404(client):
    assert client.get("/subscriptions/9999").status_code == 404
    assert client.post("/subscriptions/9999/renew").status_code == 404
    body = client.get("/subscriptions/9999").json()
    assert body["error"]["code"] == "NOT_FOUND"


def test_non_numeric_id_is_422(client):
    assert client.get("/subscriptions/abc").status_code == 422


def test_dates_are_iso(client):
    sid = sub_id(client, "Notion")
    b = client.get(f"/subscriptions/{sid}").json()
    date.fromisoformat(b["next_renewal_date"])
