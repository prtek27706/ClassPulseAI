"""
database.py – Engine, session factory, and DB initialisation.

Usage
-----
    from backend.database import init_db, get_session

    init_db()                     # create all tables (idempotent)
    with get_session() as session:
        session.add(some_object)
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session

from backend.models import Base

# ---------------------------------------------------------------------------
# Configuration – override DATABASE_URL env-var to use MySQL/PostgreSQL
# Default: SQLite file in the same directory as this module
# ---------------------------------------------------------------------------

_DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "classroom_ai.db")
DATABASE_URL: str = os.environ.get(
    "DATABASE_URL", f"sqlite:///{_DEFAULT_DB_PATH}"
)

# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

_engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
    echo=False,       # set True to log all SQL statements
)


# Enable WAL mode and foreign-key enforcement for SQLite
@event.listens_for(_engine, "connect")
def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    if DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


# ---------------------------------------------------------------------------
# Session factory
# ---------------------------------------------------------------------------

_SessionFactory = sessionmaker(bind=_engine, autoflush=True, autocommit=False)


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Yield a transactional session; commits on success, rolls back on error."""
    session: Session = _SessionFactory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Initialisation
# ---------------------------------------------------------------------------

def init_db() -> None:
    """Create all tables in the database (safe to call multiple times)."""
    Base.metadata.create_all(bind=_engine)


def drop_all_tables() -> None:
    """Destroy all tables – use only in tests / development."""
    Base.metadata.drop_all(bind=_engine)
