"""
Database engine and session management.

Uses SQLAlchemy with a synchronous driver for simplicity.
Schema uses only standard SQL types so it is portable to PostgreSQL.
"""

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from typing import Generator

from app.config import settings


def _get_engine():
    """Create and configure the SQLAlchemy engine."""
    connect_args = {}
    if settings.database_url.startswith("sqlite"):
        # Required for SQLite to work correctly with multiple threads
        connect_args["check_same_thread"] = False

    engine = create_engine(
        settings.database_url,
        connect_args=connect_args,
        echo=False,
    )

    # Enable WAL mode and foreign keys for SQLite
    if settings.database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def set_sqlite_pragmas(dbapi_conn, connection_record):
            """Apply SQLite performance and correctness pragmas on each new connection."""
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = _get_engine()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that yields a database session.

    Ensures the session is closed after each request, even on error.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables() -> None:
    """Create all database tables if they do not already exist."""
    Base.metadata.create_all(bind=engine)


def run_migrations() -> None:
    """
    Apply incremental schema migrations to an existing database.

    Each migration is wrapped in a try/except so it is idempotent —
    re-running on a database that already has the column is a no-op.
    This is a lightweight alternative to Alembic for this project.
    """
    migrations = [
        # v1 → v2: add poster_url cache column
        "ALTER TABLE movies ADD COLUMN poster_url TEXT",
        # v1 → v2: add backdrop_url cache column
        "ALTER TABLE movies ADD COLUMN backdrop_url TEXT",
        # v1 → v2: add poster_fetched sentinel (prevents repeated failed lookups)
        "ALTER TABLE movies ADD COLUMN poster_fetched INTEGER NOT NULL DEFAULT 0",
    ]

    with engine.connect() as conn:
        for stmt in migrations:
            try:
                conn.execute(text(stmt))
                conn.commit()
            except Exception:
                # Column already exists — ignore
                pass

