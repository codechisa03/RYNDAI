"""Priority-1 native accessibility and active window inspection."""

from __future__ import annotations

from typing import Any

from backend.automation.windows import WindowManager


class AccessibilityReader:
    """Extracts active window metadata and UI Automation controls when available."""

    def __init__(self) -> None:
        self.windows = WindowManager()

    def get_snapshot(self) -> dict[str, Any]:
        return {
            "active_window": self.windows.get_active_window_title(),
            "controls": [],
        }
