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


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def pytest_configure(config):
    config.addinivalue_line("markers", "unit: pure function test, no database needed")
