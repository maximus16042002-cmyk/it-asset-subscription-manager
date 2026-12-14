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
