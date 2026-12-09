"""SQLAlchemy 2.0 database engine, session factory, and initialization helpers."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, String, create_engine, event, inspect, text
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import DATABASE_URL, ensure_data_dirs


class Base(DeclarativeBase):
    """Base declarative class for the ORM models."""


@compiles(String, "postgresql")
def _pg_string(type_: String, compiler: Any, **kw: Any) -> str:
    """Plain text columns have no length limit on Postgres.

    SQLite ignores ``String(300)`` lengths, so the app never had to keep within them; Postgres would refuse a
    longer value. ``VARCHAR`` without a length behaves like SQLite.
    """
    if type(type_) is String:
        return "VARCHAR"
    return compiler.visit_string(type_, **kw)


def _strip_nul(value: Any) -> Any:
    """Postgres refuses the NUL character inside text; scraped pages sometimes contain it."""
    if isinstance(value, str):
        return value.replace("\x00", "") if "\x00" in value else value
    if isinstance(value, dict):
        return {k: _strip_nul(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(_strip_nul(v) for v in value)
    return value


def create_sqlite_engine(database_url: str = DATABASE_URL) -> Engine:
    """Create the SQLAlchemy Engine: SQLite locally, Postgres (Supabase) when its address is set."""
    is_sqlite = database_url.startswith("sqlite")
    if is_sqlite:
        eng = create_engine(database_url, connect_args={"check_same_thread": False}, future=True)
    else:
        # Supabase's pooler hands out connections per transaction: keep none open here (NullPool) and turn off
        # server-side prepared statements, which a transaction pooler cannot keep between transactions.
        eng = create_engine(
            database_url,
            poolclass=NullPool,
            pool_pre_ping=True,
            connect_args={"prepare_threshold": None, "connect_timeout": 10},
            future=True,
        )

        @event.listens_for(eng, "before_cursor_execute", retval=True)
        def _clean_params(_conn, _cursor, statement, parameters, _context, _executemany):  # type: ignore[no-untyped-def]
            return statement, _strip_nul(parameters)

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
    add_missing_columns(bind_engine)
    if bind_engine.dialect.name == "postgresql":
        lock_public_api(bind_engine)


def lock_public_api(bind_engine: Engine) -> None:
    """Row Level Security on every table, with no policy: Supabase's public API (anon key) can read nothing.

    The backend connects with the database password as the tables' owner, which is not limited by RLS, so the
    app itself works as before. Run on every start, so a table added later is never left open.

    Changing a table needs an exclusive lock that waits for every open transaction on it, so a table that is
    already locked down is left alone, and a table that is busy is skipped (it is tried again at the next start)
    rather than keeping the app from starting.
    """
    import logging

    from sqlalchemy.exc import OperationalError

    names = [t.name for t in Base.metadata.sorted_tables]
    with bind_engine.connect() as conn:
        secured = set(conn.execute(text(
            "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = current_schema() AND c.relkind = 'r' AND c.relrowsecurity"
        )).scalars())
        conn.rollback()
    for name in names:
        if name in secured:
            continue
        try:
            with bind_engine.begin() as conn:
                conn.execute(text("SET LOCAL lock_timeout = '3s'"))
                conn.execute(text(f'ALTER TABLE "{name}" ENABLE ROW LEVEL SECURITY'))
                conn.execute(text(f'REVOKE ALL ON TABLE "{name}" FROM anon, authenticated'))
        except OperationalError:
            logging.getLogger(__name__).warning("Table %s is busy; its public-API lock is checked at the next start", name)


def add_missing_columns(bind_engine: Engine) -> list[str]:
    """Add model columns that an existing table lacks (nullable columns only; nothing is dropped or changed).

    ``create_all`` creates new tables but never alters existing ones, so a column added to a model later
    would otherwise be missing from older databases.
    """
    added: list[str] = []
    insp = inspect(bind_engine)
    existing_tables = set(insp.get_table_names())
    with bind_engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if table.name not in existing_tables:
                continue
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in have or not col.nullable:
                    continue
                coltype = col.type.compile(dialect=bind_engine.dialect)
                conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {coltype}'))
                added.append(f"{table.name}.{col.name}")
    return added
