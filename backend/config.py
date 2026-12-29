"""RYNDAI backend configuration."""

from __future__ import annotations

import secrets
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the local RYNDAI backend service."""

    model_config = SettingsConfigDict(
        env_prefix="RYNDAI_",
        env_file=".env",
        extra="ignore",
    )

    host: str = Field(default="127.0.0.1", description="Loopback-only bind host")
    port: int = Field(default=8765, ge=1024, le=65535)
    db_url: str = Field(
        default="sqlite+aiosqlite:///./ryndai.db",
        description="SQLAlchemy async database URL",
    )
    session_token: str = Field(
        default_factory=lambda: secrets.token_urlsafe(32),
        description="Per-session bearer token for local IPC/API auth",
    )
    local_only: bool = Field(default=False)
    log_level: str = Field(default="INFO")
    data_dir: Path = Field(default_factory=lambda: Path.home() / ".ryndai")
    daily_cost_limit_usd: float = Field(default=5.0, ge=0.0)


def get_settings() -> Settings:
    return Settings()
