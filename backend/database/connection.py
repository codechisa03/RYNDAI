"""Async SQLAlchemy database connection and session management."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from .models import Base


class DatabaseManager:
    """Manages async SQLite/SQLAlchemy engine and sessions."""

    def __init__(self, db_url: str) -> None:
        self.db_url = db_url
        self.engine: AsyncEngine = create_async_engine(
            db_url,
            echo=False,
            future=True,
        )
        self.session_factory = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def init_db(self) -> None:
        """Create all tables if they do not exist."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def close(self) -> None:
        """Dispose of the database engine."""
        await self.engine.dispose()

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """Yield an async database session with commit/rollback handling."""
        async with self.session_factory() as sess:
            try:
                yield sess
                await sess.commit()
            except Exception:
                await sess.rollback()
                raise


_default_manager: DatabaseManager | None = None


def get_db_manager(db_url: str = "sqlite+aiosqlite:///./ryndai.db") -> DatabaseManager:
    global _default_manager
    if _default_manager is None or _default_manager.db_url != db_url:
        _default_manager = DatabaseManager(db_url)
    return _default_manager
