"""Create the ReferLoop database (PostgreSQL) if missing, run migrations and seed demo data.

Usage (from backend/):
    .venv\\Scripts\\python scripts\\init_db.py
Reads DATABASE_URL from backend/.env, e.g.
    DATABASE_URL=postgresql+psycopg://postgres:<password>@localhost:5432/referloop
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.config import settings  # noqa: E402


def ensure_database() -> None:
    url = make_url(settings.database_url)
    if not url.drivername.startswith("postgresql"):
        print(f"Using {url.drivername}; no database creation needed.")
        return
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": url.database})
        if exists:
            print(f"Database '{url.database}' already exists.")
        else:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
            print(f"Created database '{url.database}'.")
    admin.dispose()


def main() -> None:
    ensure_database()
    from app.main import run_migrations
    from app.database import SessionLocal
    from app.seed import seed

    run_migrations()
    print("Migrations applied.")
    with SessionLocal() as db:
        seed(db)
    print("Seed data loaded (skipped if companies already exist).")


if __name__ == "__main__":
    main()
