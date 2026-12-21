"""Login, tokens and role-based access."""
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.config import get_settings
from app.security import hash_password, verify_password


# ------------------------------------------------------------ login
def test_login_returns_token_and_user(anon_client):
    r = anon_client.post("/auth/login", json={"username": "admin", "password": "Admin@2026"})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["expires_in"] > 0
    assert body["user"]["role"] == "Admin"
    assert "password_hash" not in body["user"]
    me = anon_client.get("/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.json()["username"] == "admin"


def test_username_is_case_insensitive(anon_client):
    r = anon_client.post("/auth/login", json={"username": "  Viewer ", "password": "Viewer@2026"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "Viewer"


@pytest.mark.parametrize("username, password", [
    ("admin", "wrong-password"),
    ("nobody", "Admin@2026"),
    ("admin", ""),
])
def test_bad_login_is_401_with_same_message(anon_client, username, password):
    r = anon_client.post("/auth/login", json={"username": username, "password": password})
    assert r.status_code == 401
    assert r.json()["error"]["message"] == "Wrong username or password"


def test_deactivated_user_cannot_log_in_and_token_stops_working(client, anon_client, viewer_client):
    assert viewer_client.get("/assets").status_code == 200
    assert client.patch("/users/2", json={"is_active": False}).status_code == 200
    assert viewer_client.get("/assets").status_code == 401          # existing token is rejected now
    r = anon_client.post("/auth/login", json={"username": "viewer", "password": "Viewer@2026"})
    assert r.status_code == 401


# ------------------------------------------------------------ tokens
def test_every_data_endpoint_needs_login(anon_client):
    for path in ("/employees", "/assets", "/subscriptions", "/dashboard/summary", "/budget",
                 "/dashboard/recommendations", "/meta/options", "/assets/export", "/users"):
        r = anon_client.get(path)
        assert r.status_code == 401, path
        assert r.headers["WWW-Authenticate"] == "Bearer"
        assert r.json()["error"]["code"] == "UNAUTHORIZED"


def test_health_stays_public(anon_client):
    assert anon_client.get("/health").status_code == 200


def _token(**overrides):
    now = datetime.now(UTC)
    payload = {"sub": "1", "role": "Admin", "iat": now, "exp": now + timedelta(minutes=5), **overrides}
    return jwt.encode(payload, get_settings().jwt_secret, algorithm="HS256")


@pytest.mark.parametrize("token, message", [
    (_token(exp=datetime.now(UTC) - timedelta(seconds=1)), "expired"),
    ("not.a.jwt", "Invalid"),
    (jwt.encode({"sub": "1", "exp": 9999999999}, "a-different-secret-key-of-32-chars!!", algorithm="HS256"), "Invalid"),
    (_token(sub="999"), "not active"),
    (_token(sub="abc"), "Invalid"),
])
def test_bad_tokens_are_rejected(anon_client, token, message):
    r = anon_client.get("/assets", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401
    assert message in r.json()["error"]["message"]


def test_role_comes_from_database_not_token(anon_client):
    # A token claiming Admin for the Viewer account must not grant write access.
    forged = _token(sub="2", role="Admin")
    r = anon_client.post("/employees", headers={"Authorization": f"Bearer {forged}"},
                         json={"employee_id": "EMP900", "employee_name": "X", "email": "x@example.com",
                               "department": "IT"})
    assert r.status_code == 403


# ------------------------------------------------------------ roles
@pytest.mark.parametrize("method, path, body", [
    ("post", "/employees", {"employee_id": "EMP900", "employee_name": "X", "email": "x@example.com",
                            "department": "IT"}),
    ("patch", "/employees/1", {"department": "IT"}),
    ("patch", "/assets/1", {"notes": "x"}),
    ("post", "/assets/1/unassign", None),
    ("patch", "/subscriptions/1", {"notes": "x"}),
    ("post", "/subscriptions/1/renew", None),
    ("put", "/budget/2027-01", {"amount": 1000}),
    ("get", "/users", None),
])
def test_viewer_cannot_change_anything(viewer_client, method, path, body):
    r = getattr(viewer_client, method)(path, json=body) if body is not None else getattr(viewer_client, method)(path)
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "FORBIDDEN"


def test_viewer_can_read_everything(viewer_client):
    for path in ("/employees", "/assets", "/subscriptions", "/dashboard/summary", "/budget",
                 "/dashboard/recommendations", "/assets/export"):
        assert viewer_client.get(path).status_code == 200, path


# ------------------------------------------------------------ user management
def test_admin_creates_user_who_can_log_in(client, anon_client):
    r = client.post("/users", json={"username": "Ravi.K", "full_name": "Ravi K", "password": "longpassword1",
                                    "role": "Viewer"})
    assert r.status_code == 201 and r.json()["username"] == "ravi.k"
    assert anon_client.post("/auth/login", json={"username": "ravi.k", "password": "longpassword1"}).status_code == 200
    dup = client.post("/users", json={"username": "RAVI.K", "full_name": "Other", "password": "longpassword2"})
    assert dup.status_code == 409


@pytest.mark.parametrize("body, field", [
    ({"username": "ab", "full_name": "X", "password": "longpassword1"}, "username"),
    ({"username": "has space", "full_name": "X", "password": "longpassword1"}, "username"),
    ({"username": "okname", "full_name": "X", "password": "short"}, "password"),
    ({"username": "okname", "full_name": "X", "password": "longpassword1", "role": "Owner"}, "role"),
])
def test_user_validation(client, body, field):
    r = client.post("/users", json=body)
    assert r.status_code == 422
    assert any(d["field"] == field for d in r.json()["error"]["details"])


def test_password_reset(client, anon_client):
    assert client.patch("/users/2", json={"password": "brand-new-pass"}).status_code == 200
    assert anon_client.post("/auth/login", json={"username": "viewer", "password": "Viewer@2026"}).status_code == 401
    assert anon_client.post("/auth/login", json={"username": "viewer", "password": "brand-new-pass"}).status_code == 200


def test_admin_cannot_lock_themselves_out(client):
    r = client.patch("/users/1", json={"role": "Viewer"})
    assert r.status_code == 409
    assert client.patch("/users/1", json={"is_active": False}).status_code == 409


def test_last_admin_cannot_be_removed_by_another_admin(client, anon_client):
    client.post("/users", json={"username": "admin2", "full_name": "Second", "password": "longpassword1",
                                "role": "Admin"})
    tok = anon_client.post("/auth/login", json={"username": "admin2", "password": "longpassword1"}).json()
    h = {"Authorization": f"Bearer {tok['access_token']}"}
    assert anon_client.patch("/users/1", json={"role": "Viewer"}, headers=h).status_code == 200
    # admin2 is now the only active Admin and cannot demote themselves
    assert anon_client.patch(f"/users/{tok['user']['id']}", json={"role": "Viewer"}, headers=h).status_code == 409


# ------------------------------------------------------------ hashing (no DB)
@pytest.mark.unit
def test_password_hash_round_trip():
    h = hash_password("s3cret pass", iterations=1000)
    assert h.startswith("pbkdf2_sha256$1000$")
    assert verify_password("s3cret pass", h)
    assert not verify_password("s3cret pas", h)
    assert hash_password("same", iterations=1000) != hash_password("same", iterations=1000)  # random salt
    assert not verify_password("x", "garbage") and not verify_password("x", "md5$1$a$b")
