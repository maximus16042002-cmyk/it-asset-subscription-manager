NEW = {"employee_id": "emp100", "employee_name": "Test Person", "email": "Test.Person@Example.com",
       "department": "Engineering"}


def test_create_employee_normalises_and_defaults_active(client):
    r = client.post("/employees", json=NEW)
    assert r.status_code == 201
    body = r.json()
    assert body["employee_id"] == "EMP100"
    assert body["email"] == "test.person@example.com"
    assert body["employment_status"] == "Active"


def test_employee_id_must_be_unique(client):
    r = client.post("/employees", json={**NEW, "employee_id": "emp001"})
    assert r.status_code == 409
    assert r.json()["error"]["details"][0]["field"] == "employee_id"


def test_email_must_be_unique_case_insensitive(client):
    r = client.post("/employees", json={**NEW, "email": "AARAV.MENON@example.com"})
    assert r.status_code == 409
    assert r.json()["error"]["details"][0]["field"] == "email"


def test_invalid_email_and_missing_fields(client):
    r = client.post("/employees", json={"employee_id": "E1", "email": "not-an-email"})
    assert r.status_code == 422
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert {"email", "employee_name", "department"} <= fields


def test_filter_by_department(client):
    r = client.get("/employees", params={"department": "Engineering"})
    assert r.status_code == 200
    assert r.json()["count"] == 2
    assert all(e["department"] == "Engineering" for e in r.json()["items"])


def test_update_employee(client):
    r = client.patch("/employees/5", json={"department": "Finance", "employment_status": "Inactive"})
    assert r.status_code == 200
    assert r.json()["department"] == "Finance"
    assert r.json()["employment_status"] == "Inactive"


def test_update_cannot_steal_another_email(client):
    r = client.patch("/employees/2", json={"email": "aarav.menon@example.com"})
    assert r.status_code == 409


def test_unknown_employee_is_404(client):
    assert client.get("/employees/9999").status_code == 404
    assert client.patch("/employees/9999", json={"department": "X"}).status_code == 404


def test_employee_detail_lists_assigned_assets(client):
    body = client.get("/employees/1").json()
    assert body["assigned_asset_count"] == 2
    assert [a["asset_code"] for a in body["assigned_assets"]] == ["AST-LAP-001", "AST-MON-001"]
