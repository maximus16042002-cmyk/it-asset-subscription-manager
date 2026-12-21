"""Test setup.

API tests run against a real PostgreSQL database named by TEST_DATABASE_URL
(a separate database, never the one you develop on). The schema is built
once per run from db/schema.sql, and before every API test the data is
reloaded from db/seed.sql, so each test starts from the same known data and
the SQL files themselves get tested.
"""
import os
from pathlib import Path

import psycopg
import pytest
from dotenv_shim import load_env  # tiny local helper, see dotenv_shim.py

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_SQL = (ROOT / "db" / "schema.sql").read_text(encoding="utf-8")
SEED_SQL = (ROOT / "db" / "seed.sql").read_text(encoding="utf-8")

load_env(ROOT / ".env")
TEST_DB_URL = os.environ.get("TEST_DATABASE_URL")
if not TEST_DB_URL:
    raise RuntimeError("Set TEST_DATABASE_URL (see .env.example) to run the API tests")

# The app reads DATABASE_URL when it is imported, so point it at the test DB first.
os.environ["DATABASE_URL"] = TEST_DB_URL
# Tokens in tests are signed with a throwaway key unless one is already set.
os.environ.setdefault("JWT_SECRET", "test-only-signing-key-0123456789-abcdefghijklmnop")

# psycopg wants a plain postgresql:// URL (without SQLAlchemy's +psycopg part).
PLAIN_URL = TEST_DB_URL.replace("postgresql+psycopg://", "postgresql://")


def _ensure_database_exists() -> None:
    base, db_name = PLAIN_URL.rsplit("/", 1)
    with psycopg.connect(f"{base}/postgres", autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,)).fetchone()
        if not exists:
            conn.execute(f'CREATE DATABASE "{db_name}"')


@pytest.fixture(scope="session", autouse=True)
def _create_schema():
    _ensure_database_exists()
    with psycopg.connect(PLAIN_URL, autocommit=True) as conn:
        conn.execute(SCHEMA_SQL)


@pytest.fixture(autouse=True)
def seeded_db(request):
    """Reload the sample data before each API test (pure unit tests skip this)."""
    if request.node.get_closest_marker("unit"):
        yield
        return
    with psycopg.connect(PLAIN_URL, autocommit=True) as conn:  # new connection -> fresh pg_temp
        conn.execute(SEED_SQL)
    yield


# Seeded users (db/seed.sql restarts ids, so these are fixed).
ADMIN_ID, VIEWER_ID = 1, 2


def _client(user_id: int | None, role: str | None):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.security import create_access_token

    c = TestClient(app)
    if user_id is not None:
        token, _ = create_access_token(user_id, role)
        c.headers["Authorization"] = f"Bearer {token}"
    return c


@pytest.fixture
def client():
    """Signed in as the seeded Admin (full access). Most API tests use this."""
    with _client(ADMIN_ID, "Admin") as c:
        yield c


@pytest.fixture
def viewer_client():
    """Signed in as the seeded Viewer (read only)."""
    with _client(VIEWER_ID, "Viewer") as c:
        yield c


@pytest.fixture
def anon_client():
    """Not signed in."""
    with _client(None, None) as c:
        yield c


def pytest_configure(config):
    config.addinivalue_line("markers", "unit: pure function test, no database needed")
