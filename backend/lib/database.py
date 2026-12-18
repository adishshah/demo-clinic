"""SQLAlchemy engine + session factory for the ClinicFlow SQLite database.

Zero-budget rule: SQLite ships with Python, so the prototype runs locally with no
database server and no credentials. DATABASE_URL (backend/.env) can point at any
SQLAlchemy URL later without touching app code.

NOTE (documented assumption): the original project plan mentioned SQLite too — this
pod runs the prototype exactly on SQLite via SQLAlchemy 2.x.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

DB_PATH = ROOT_DIR / "clinicflow.db"
DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{DB_PATH}")

IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
)


if IS_SQLITE:

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _record):  # pragma: no cover - driver hook
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    """FastAPI dependency: one session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create tables when missing. Entities are imported lazily to dodge a circular import."""
    from models import entities  # noqa: F401  (registers the mappers)

    Base.metadata.create_all(engine)
