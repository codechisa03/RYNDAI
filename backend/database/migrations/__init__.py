"""Lightweight schema migration support for RYNDAI SQLite database."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from backend.database.models import Base

SCHEMA_VERSION = 1


async def apply_migrations(engine: AsyncEngine) -> int:
    """Ensure all ORM tables exist and record schema version."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
            )
        )
        await conn.execute(
            text(
                "INSERT OR IGNORE INTO schema_migrations (version, applied_at) "
                "VALUES (:v, datetime('now'))"
            ),
            {"v": SCHEMA_VERSION},
        )
    return SCHEMA_VERSION
