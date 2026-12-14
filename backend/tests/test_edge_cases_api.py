"""Invalid ids, PATCH with null, and malformed requests: always a clean JSON error, never a raw 500."""
import pytest

HUGE = 99_999_999_999  # larger than a PostgreSQL INTEGER


@pytest.mark.parametrize("path", [f"/employees/{HUGE}", f"/assets/{HUGE}", f"/subscriptions/{HUGE}",
                                  "/assets/-1", "/employees/0"])
def test_out_of_range_ids_are_404(client, path):
    r = client.get(path)
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_assign_to_out_of_range_employee_is_404(client):
    lap = client.get("/assets", params={"search": "AST-LAP-003"}).json()["items"][0]["id"]
    r = client.post(f"/assets/{lap}/assign", json={"employee_id": HUGE})
    assert r.status_code == 404


def test_huge_license_count_is_422(client):
    sid = client.get("/subscriptions", params={"search": "GitHub"}).json()["items"][0]["id"]
    r = client.patch(f"/subscriptions/{sid}", json={"total_licenses": HUGE})
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "total_licenses"


def test_patch_null_clears_notes(client):
    aid = client.get("/assets", params={"search": "AST-LAP-001"}).json()["items"][0]["id"]
    assert client.get(f"/assets/{aid}").json()["notes"]  # seed has notes
    r = client.patch(f"/assets/{aid}", json={"notes": None})
    assert r.status_code == 200 and r.json()["notes"] is None

    sid = client.get("/subscriptions", params={"search": "Google Workspace"}).json()["items"][0]["id"]
    r = client.patch(f"/subscriptions/{sid}", json={"notes": None})
    assert r.status_code == 200 and r.json()["notes"] is None


@pytest.mark.parametrize("path, body", [
    ("/assets/1", {"asset_name": None}),
    ("/subscriptions/1", {"subscription_cost": None}),
    ("/employees/1", {"email": None}),
])
def test_patch_null_on_required_field_is_422(client, path, body):
    r = client.patch(path, json=body)
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["message"] == "cannot be empty"


def test_malformed_json_is_422(client):
    r = client.post("/employees", content="{bad", headers={"Content-Type": "application/json"})
    assert r.status_code == 422
    assert r.json()["error"]["details"][0] == {"field": "body", "message": "is not valid JSON"}


def test_out_of_range_assigned_employee_filter_is_empty_not_500(client):
    for value in (HUGE, 0, -1):
        r = client.get("/assets", params={"assigned_employee_id": value})
        assert r.status_code == 200
        assert r.json()["items"] == []


@pytest.mark.parametrize("path", ["/employees", "/assets", "/subscriptions"])
@pytest.mark.parametrize("text", ["%", "_", "\\"])
def test_search_wildcards_are_literal(client, path, text):
    # No seeded record contains %, _ or a backslash, so a literal search finds nothing.
    r = client.get(path, params={"search": text})
    assert r.status_code == 200
    assert r.json()["items"] == []


def test_db_rejects_lowercase_duplicate_employee_id_directly(client):
    from sqlalchemy.exc import IntegrityError
    from app.database import SessionLocal
    from app.models import Employee

    db = SessionLocal()
    try:
        db.add(Employee(
            employee_id="emp001",  # seeded row is EMP001
            employee_name="Bypass Test",
            email="bypass.emp@example.com",
            department="Engineering",
        ))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    finally:
        db.close()


def test_db_rejects_lowercase_duplicate_asset_code_directly(client):
    from datetime import date
    from decimal import Decimal
    from sqlalchemy.exc import IntegrityError
    from app.database import SessionLocal
    from app.models import Asset

    db = SessionLocal()
    try:
        db.add(Asset(
            asset_code="ast-lap-001",  # seeded row is AST-LAP-001
            asset_name="Bypass Laptop",
            asset_category="Laptop",
            brand="Dell",
            model="XPS",
            serial_number="SN-BYPASS-1",
            purchase_date=date(2026, 1, 1),
            purchase_price=Decimal("50000.00"),
            warranty_expiry_date=date(2027, 1, 1),
        ))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    finally:
        db.close()


def test_integrity_error_handler_returns_409_on_case_insensitive_asset_index(client, monkeypatch):
    # Simulate a race where two requests pass _ensure_code_unique concurrently and the DB unique index fires.
    monkeypatch.setattr("app.services.assets._ensure_code_unique", lambda *args, **kwargs: None)
    r = client.post("/assets", json={
        "asset_code": "ast-lap-001",
        "asset_name": "Race Laptop",
        "asset_category": "Laptop",
        "brand": "Apple",
        "model": "MacBook Pro",
        "serial_number": "SN-RACE-1",
        "purchase_date": "2026-01-10",
        "purchase_price": 100000,
        "warranty_expiry_date": "2027-01-10",
    })
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "CONFLICT"
    assert "uq_assets_asset_code" in r.json()["error"]["details"][0]["message"]
