"""Async SQLAlchemy engine configured for SQLite WAL mode or Supabase PostgreSQL."""

from collections.abc import AsyncGenerator
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all AgentProof ORM models."""


def normalize_database_url(database_url: str) -> str:
    """Normalize any Postgres URI scheme (postgres://, postgresql://, +psycopg, +psycopg2) to postgresql+asyncpg://."""
    url = database_url.strip()
    for prefix in (
        "postgres://",
        "postgresql://",
        "postgresql+psycopg://",
        "postgresql+psycopg2://",
    ):
        if url.startswith(prefix):
            url = "postgresql+asyncpg://" + url[len(prefix) :]
            break
    return url


def _split_asyncpg_ssl(database_url: str) -> tuple[str, dict[str, object]]:
    """Strip sslmode/channel_binding query params unsupported by asyncpg and map to connect_args."""
    parsed = urlparse(database_url)
    if not parsed.query:
        return database_url, {}
    qs = parse_qs(parsed.query, keep_blank_values=True)
    connect_args: dict[str, object] = {}
    if "sslmode" in qs:
        mode = qs.pop("sslmode", [""])[0]
        if mode in {"require", "verify-ca", "verify-full"}:
            connect_args["ssl"] = "require"
    qs.pop("channel_binding", None)
    new_query = urlencode({k: v[0] for k, v in qs.items()})
    clean_url = urlunparse(parsed._replace(query=new_query))
    return clean_url, connect_args


def _create_engine(raw_url: str) -> AsyncEngine:
    database_url = normalize_database_url(raw_url)
    is_sqlite = database_url.startswith("sqlite")
    if is_sqlite:
        connect_args: dict[str, object] = {"check_same_thread": False}
    else:
        database_url, connect_args = _split_asyncpg_ssl(database_url)

    eng = create_async_engine(
        database_url,
        echo=False,
        future=True,
        pool_pre_ping=not is_sqlite,
        connect_args=connect_args,
    )
    if is_sqlite:

        @event.listens_for(eng.sync_engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection: object, _record: object) -> None:
            cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA busy_timeout=5000;")
            cursor.close()

    return eng


settings = get_settings()
engine = _create_engine(settings.database_url)
async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session."""
    async with async_session_factory() as session:
        yield session


async def init_db() -> None:
    """Create all tables and apply non-destructive, versioned schema migrations."""
    from sqlalchemy import text

    import app.models.entities  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version VARCHAR(64) PRIMARY KEY, "
                "applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
            )
        )
        applied = (
            await conn.execute(
                text("SELECT 1 FROM schema_migrations WHERE version = '0001_execution_mode_text'")
            )
        ).scalar()
        if not applied:
            if conn.dialect.name == "postgresql":
                await conn.execute(
                    text("ALTER TABLE tasks ALTER COLUMN execution_mode TYPE TEXT")
                )
            await conn.execute(
                text("INSERT INTO schema_migrations (version) VALUES ('0001_execution_mode_text')")
            )
