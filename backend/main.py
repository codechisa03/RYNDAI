"""RYNDAI FastAPI backend application factory and loopback entrypoint."""

from __future__ import annotations

import sys

if sys.platform == "win32":
    # Must precede imports of capture, automation and any windowing toolkit.
    import ctypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    user32.GetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    user32.AreDpiAwarenessContextsEqual.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    if not user32.SetProcessDpiAwarenessContext(-4):
        # A host may have already set the required context.
        if not user32.AreDpiAwarenessContextsEqual(
            user32.GetThreadDpiAwarenessContext(), -4
        ):
            raise RuntimeError("Per-monitor V2 DPI awareness unavailable")

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from backend.api.deps import AppState
from backend.api.routes import v1_router
from backend.api.websocket import ws_router
from backend.config import Settings, get_settings
from backend.database.connection import DatabaseManager
from backend.database.migrations import apply_migrations


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    db = DatabaseManager(cfg.db_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await apply_migrations(db.engine)
        app.state.ryndai = AppState(cfg, db)
        try:
            yield
        finally:
            await db.close()

    app = FastAPI(title="RYNDAI Backend", version="0.1.0", lifespan=lifespan)
    app.include_router(v1_router)
    app.include_router(ws_router)
    return app


app = create_app()

if __name__ == "__main__":
    cfg = get_settings()
    # Loopback-only binding for local security.
    uvicorn.run(app, host="127.0.0.1", port=cfg.port, log_level=cfg.log_level.lower())
