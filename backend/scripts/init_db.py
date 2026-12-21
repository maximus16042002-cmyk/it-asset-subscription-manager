"""Create the tables and load the sample data without needing psql.

Usage (from the backend folder, with the virtualenv active):
    python scripts/init_db.py            # schema + sample data
    python scripts/init_db.py --no-seed  # empty tables only
    python scripts/init_db.py --if-empty # only if the tables do not exist yet
                                         # (used on start-up by the hosted demo)

It reads DATABASE_URL from the environment / .env, exactly like the API.
WARNING: db/schema.sql drops and recreates the tables, so existing data is lost.
"""
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make `app` importable
from app.config import REPO_ROOT, get_settings  # noqa: E402


def run_sql_file(conn: psycopg.Connection, path: Path) -> None:
    print(f"Running {path.relative_to(REPO_ROOT)} ...")
    conn.execute(path.read_text(encoding="utf-8"))


def main() -> None:
    url = get_settings().database_url.replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(url, autocommit=True) as conn:
        if "--if-empty" in sys.argv and conn.execute("SELECT to_regclass('public.users')").fetchone()[0]:
            print("Tables already exist; leaving the data alone.")
            return
        run_sql_file(conn, REPO_ROOT / "db" / "schema.sql")
        if "--no-seed" not in sys.argv:
            run_sql_file(conn, REPO_ROOT / "db" / "seed.sql")
        counts = conn.execute(
            "SELECT (SELECT count(*) FROM employees), (SELECT count(*) FROM assets), "
            "(SELECT count(*) FROM subscriptions)"
        ).fetchone()
    print(f"Done. employees={counts[0]} assets={counts[1]} subscriptions={counts[2]}")


if __name__ == "__main__":
    main()
