"""Windows window management and accurate allowlisted application launching."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys

ALLOWED_APPS: dict[str, list[str]] = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "explorer": ["explorer.exe"],
    "files": ["explorer.exe"],
    "chrome": ["chrome.exe"],
    "edge": ["msedge.exe"],
    "vscode": ["code"],
    "word": ["winword.exe"],
    "excel": ["excel.exe"],
    "powerpoint": ["powerpnt.exe"],
    "paint": ["mspaint.exe"],
}

URI_APPS: dict[str, str] = {
    "antivirus": "windowsdefender:",
    "windows security": "windowsdefender:",
    "defender": "windowsdefender:",
    "settings": "ms-settings:",
}

_ALIASES: dict[str, str] = {
    "anti-virus": "antivirus",
    "anti virus": "antivirus",
    "windows defender": "antivirus",
    "microsoft defender": "antivirus",
    "security": "antivirus",
    "calc": "calculator",
    "google chrome": "chrome",
    "microsoft edge": "edge",
    "file explorer": "explorer",
    "vs code": "vscode",
    "visual studio code": "vscode",
    "ms paint": "paint",
}


def resolve_app_name(raw: str) -> str:
    cleaned = raw.strip().lower()
    return _ALIASES.get(cleaned, cleaned)


class WindowManager:
    """Queries active windows and launches allowlisted desktop apps."""

    def __init__(self) -> None:
        self._user32 = ctypes.WinDLL("user32.dll") if sys.platform == "win32" else None

    def matches_source(self, source_id: str, pid: int | None, point: tuple[int, int] | None) -> bool:
        """Require the same visible top-level HWND, process and hit target."""
        from ctypes import wintypes

        user = self._user32
        if not user or not pid:
            return False
        user.GetForegroundWindow.restype = wintypes.HWND
        hwnd = user.GetForegroundWindow()
        if not hwnd or source_id != f"win:{hwnd}":
            return False
        owner = wintypes.DWORD()
        handle = wintypes.HWND(hwnd)
        if (not user.GetWindowThreadProcessId(handle, ctypes.byref(owner))
                or pid != owner.value or user.IsIconic(handle) or not user.IsWindowVisible(handle)):
            return False
        if point is not None:
            user.WindowFromPoint.restype = wintypes.HWND
            user.GetAncestor.restype = wintypes.HWND
            hit = user.WindowFromPoint(wintypes.POINT(*point))
            if not hit or user.GetAncestor(wintypes.HWND(hit), 2) != hwnd:
                return False
        return user.GetForegroundWindow() == hwnd

    def get_active_window_title(self) -> str:
        if not self._user32:
            return ""
        hwnd = self._user32.GetForegroundWindow()
        if not hwnd:
            return ""
        length = self._user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        self._user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value

    def launch_application(self, app_name: str) -> dict[str, str | bool]:
        key = resolve_app_name(app_name)
        if key in URI_APPS:
            uri = URI_APPS[key]
            if sys.platform == "win32":
                try:
                    os.startfile(uri)  # noqa: S606
                    return {"ok": True, "application": key, "uri": uri}
                except OSError as exc:
                    return {"ok": False, "error": str(exc)}
            return {"ok": False, "error": f"URI launch '{uri}' requires Windows."}

        if key not in ALLOWED_APPS:
            return {"ok": False, "error": f"Application '{app_name}' is not in the allowlist."}
        cmd = ALLOWED_APPS[key]
        try:
            subprocess.Popen(cmd, shell=False)
            return {"ok": True, "application": key}
        except OSError as exc:
            return {"ok": False, "error": str(exc)}
