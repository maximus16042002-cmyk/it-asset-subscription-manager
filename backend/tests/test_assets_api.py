from datetime import timedelta

from app.services.dates import today_ist

TODAY = today_ist()


def new_asset(**overrides):
    body = {
        "asset_code": "AST-TEST-001", "asset_name": "Test Laptop", "asset_category": "Laptop",
        "brand": "Dell", "model": "XPS 13", "serial_number": "SN-TEST-1",
        "purchase_date": str(TODAY - timedelta(days=10)), "purchase_price": 85000.50,
        "warranty_expiry_date": str(TODAY + timedelta(days=355)),
    }
    body.update(overrides)
    return body


def asset_id(client, code):
    return client.get("/assets", params={"search": code}).json()["items"][0]["id"]


def employee_pk(client, code):
    return next(e["id"] for e in client.get("/employees").json()["items"] if e["employee_id"] == code)


# ------------------------------------------------------------ create
def test_new_asset_is_available_by_default(client):
    r = client.post("/assets", json=new_asset())
    assert r.status_code == 201
    assert r.json()["asset_status"] == "Available"
    assert r.json()["purchase_price"] == 85000.5


def test_asset_code_must_be_unique(client):
    r = client.post("/assets", json=new_asset(asset_code="ast-lap-001"))
    assert r.status_code == 409


def test_price_must_be_positive(client):
    r = client.post("/assets", json=new_asset(purchase_price=0))
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "purchase_price"


def test_warranty_cannot_be_before_purchase(client):
    r = client.post("/assets", json=new_asset(warranty_expiry_date=str(TODAY - timedelta(days=20))))
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "warranty_expiry_date"


def test_invalid_category_rejected(client):
    assert client.post("/assets", json=new_asset(asset_category="Tablet")).status_code == 422


def test_create_with_employee_is_assigned(client):
    r = client.post("/assets", json=new_asset(assigned_employee_id=employee_pk(client, "EMP005")))
    assert r.status_code == 201
    assert r.json()["asset_status"] == "Assigned"
    assert len(r.json()["assignment_history"]) == 1


# ------------------------------------------------------------ assign / unassign
def test_assign_and_unassign_flow(client):
    aid = asset_id(client, "AST-LAP-003")
    emp = employee_pk(client, "EMP005")

    r = client.post(f"/assets/{aid}/assign", json={"employee_id": emp})
    assert r.status_code == 200
    assert r.json()["asset_status"] == "Assigned"
    assert r.json()["assigned_employee"]["employee_id"] == "EMP005"
    assert r.json()["assignment_history"][0]["unassigned_at"] is None

    # now visible in "assets assigned to this employee"
    held = client.get("/assets", params={"assigned_employee_id": emp}).json()["items"]
    assert [a["asset_code"] for a in held] == ["AST-LAP-003"]

    r = client.post(f"/assets/{aid}/unassign")
    assert r.status_code == 200
    assert r.json()["asset_status"] == "Available"
    assert r.json()["assigned_employee"] is None
    assert r.json()["assignment_history"][0]["unassigned_at"] is not None


def test_cannot_assign_to_inactive_employee(client):
    r = client.post(f"/assets/{asset_id(client, 'AST-LAP-003')}/assign",
                    json={"employee_id": employee_pk(client, "EMP006")})
    assert r.status_code == 409
    assert "Inactive" in r.json()["error"]["message"]


def test_cannot_assign_maintenance_or_retired(client):
    for code in ("AST-DSK-001", "AST-LAP-004"):
        r = client.post(f"/assets/{asset_id(client, code)}/assign", json={"employee_id": 1})
        assert r.status_code == 409


def test_cannot_assign_twice(client):
    r = client.post(f"/assets/{asset_id(client, 'AST-LAP-001')}/assign",
                    json={"employee_id": employee_pk(client, "EMP005")})
    assert r.status_code == 409
    assert "already assigned" in r.json()["error"]["message"]


def test_unassign_when_not_assigned(client):
    assert client.post(f"/assets/{asset_id(client, 'AST-LAP-003')}/unassign").status_code == 409


def test_assign_unknown_ids(client):
    assert client.post("/assets/9999/assign", json={"employee_id": 1}).status_code == 404
    aid = asset_id(client, "AST-LAP-003")
    assert client.post(f"/assets/{aid}/assign", json={"employee_id": 9999}).status_code == 404


# ------------------------------------------------------------ update
def test_patch_details_and_notes(client):
    aid = asset_id(client, "AST-LAP-003")
    r = client.patch(f"/assets/{aid}", json={"notes": "New battery fitted", "purchase_price": 70000})
    assert r.status_code == 200
    assert r.json()["notes"] == "New battery fitted"
    assert r.json()["purchase_price"] == 70000


def test_patch_status_rules(client):
    available = asset_id(client, "AST-LAP-003")
    assigned = asset_id(client, "AST-LAP-001")
    # status 'Assigned' only through /assign
    assert client.patch(f"/assets/{available}", json={"asset_status": "Assigned"}).status_code == 409
    # assigned asset must be unassigned before it can go to maintenance
    assert client.patch(f"/assets/{assigned}", json={"asset_status": "Under Maintenance"}).status_code == 409
    # available -> under maintenance is fine
    r = client.patch(f"/assets/{available}", json={"asset_status": "Under Maintenance"})
    assert r.status_code == 200 and r.json()["asset_status"] == "Under Maintenance"


def test_patch_cannot_break_warranty_rule(client):
    aid = asset_id(client, "AST-LAP-003")
    r = client.patch(f"/assets/{aid}", json={"warranty_expiry_date": "2000-01-01"})
    assert r.status_code == 422


def test_patch_rejects_assignment_field(client):
    r = client.patch(f"/assets/{asset_id(client, 'AST-LAP-003')}", json={"assigned_employee_id": 1})
    assert r.status_code == 422


# ------------------------------------------------------------ list
def test_filters_from_brief_example(client):
    r = client.get("/assets", params={"status": "Available", "category": "Laptop"})
    assert [a["asset_code"] for a in r.json()["items"]] == ["AST-LAP-003"]


def test_sort_by_price_desc(client):
    prices = [a["purchase_price"] for a in
              client.get("/assets", params={"sort_by": "purchase_price", "order": "desc"}).json()["items"]]
    assert prices == sorted(prices, reverse=True)


def test_search_by_serial_number(client):
    r = client.get("/assets", params={"search": "pf4kx"})
    assert [a["asset_code"] for a in r.json()["items"]] == ["AST-LAP-002"]


def test_bad_sort_field_is_422(client):
    assert client.get("/assets", params={"sort_by": "brand; drop table assets"}).status_code == 422
