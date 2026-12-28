"""Versioned migration 0001: widen tasks.execution_mode to TEXT (non-destructive)."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection


async def upgrade(conn: AsyncConnection) -> None:
    if conn.dialect.name == "postgresql":
        await conn.execute(text("ALTER TABLE tasks ALTER COLUMN execution_mode TYPE TEXT"))
