"""Permission configuration and operating modes for RYNDAI."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from pydantic import BaseModel, Field


class OperatingMode(str, Enum):
    OBSERVE = "observe"
    GUIDE = "guide"
    ASSIST = "assist"
    ASSISTED = "assisted"
    AUTONOMOUS = "autonomous"


class PermissionConfig(BaseModel):
    mode: OperatingMode = OperatingMode.ASSIST
    local_only: bool = False
    allowlisted_apps: list[str] = Field(default_factory=list)
    blocklisted_apps: list[str] = Field(
        default_factory=lambda: ["1password", "bitwarden", "keepass", "cmd", "powershell"]
    )
    restricted_folders: list[str] = Field(
        default_factory=lambda: [str(Path.home() / ".ssh"), str(Path.home() / ".aws")]
    )
    approved_workspaces: list[str] = Field(default_factory=list)
    require_confirmation_for_consequential: bool = True
    screen_sharing_enabled: bool = True
    microphone_enabled: bool = True

    def is_app_allowed(self, app_name: str) -> bool:
        normalized = app_name.strip().lower()
        if any(b.lower() == normalized for b in self.blocklisted_apps):
            return False
        if self.allowlisted_apps:
            return any(a.lower() == normalized for a in self.allowlisted_apps)
        return True

    def is_path_restricted(self, target_path: str) -> bool:
        resolved = Path(target_path).resolve()
        for restricted in self.restricted_folders:
            try:
                r_path = Path(restricted).resolve()
                if resolved == r_path or r_path in resolved.parents:
                    return True
            except OSError:
                continue
        return False
