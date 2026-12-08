"""SQLAlchemy 2.0 database engine, session factory, and initialization helpers."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATABASE_URL, ensure_data_dirs


class Base(DeclarativeBase):
    """Base declarative class for the ORM models."""


def create_sqlite_engine(database_url: str = DATABASE_URL) -> Engine:
    """Create a SQLAlchemy Engine tuned for local SQLite concurrency."""
    is_sqlite = database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    eng = create_engine(
        database_url,
        connect_args=connect_args,
        future=True,
    )

    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            if ":memory:" not in database_url:
                cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return eng


# Ensure data directory exists before creating default file-backed SQLite engine
if DATABASE_URL.startswith("sqlite") and ":memory:" not in DATABASE_URL:
    ensure_data_dirs()

engine: Engine = create_sqlite_engine(DATABASE_URL)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine: Engine | None = None) -> None:
    """Create all database tables (no migrations: new tables only)."""
    bind_engine = target_engine or engine
    if bind_engine is engine:
        ensure_data_dirs()

    # Import models so metadata is populated
    import app.db.models  # noqa: F401

    Base.metadata.create_all(bind=bind_engine)
