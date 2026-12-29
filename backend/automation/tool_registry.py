"""Validated tool catalog for executing StructuredActions."""

from __future__ import annotations

from threading import Lock
from typing import Any

from backend.agent.decision_engine import ActionType, StructuredAction
from backend.security.permissions import PermissionConfig

from .browser import BrowserController
from .files import FileManager
from .keyboard import KeyboardController
from .mouse import MouseController
from .windows import WindowManager

_writer = Lock()
_foreground = {
    ActionType.OPEN_APPLICATION, ActionType.OPEN_URL, ActionType.FOCUS_WINDOW,
    ActionType.SWITCH_WINDOW, ActionType.CLICK, ActionType.RIGHT_CLICK,
    ActionType.DOUBLE_CLICK, ActionType.MOVE_MOUSE, ActionType.DRAG_AND_DROP,
    ActionType.SCROLL, ActionType.TYPE_TEXT, ActionType.PRESS_KEY,
    ActionType.KEYBOARD_SHORTCUT, ActionType.COPY, ActionType.PASTE,
    ActionType.SELECT_TEXT,
}


class ToolRegistry:
    """Dispatches only validated StructuredActions; never executes raw shell commands."""

    def __init__(self, permissions: PermissionConfig) -> None:
        self.permissions = permissions
        self.mouse = MouseController()
        self.keyboard = KeyboardController()
        self.windows = WindowManager()
        self.files = FileManager(permissions)
        self.browser = BrowserController()

    def release_all_inputs(self) -> None:
        self.mouse.release_all()
        self.keyboard.release_modifiers()

    async def execute(self, action: StructuredAction) -> dict[str, Any]:
        if action.action not in _foreground:
            return await self._dispatch(action)
        # A waiting writer would be acting on an obsolete observation.
        if not _writer.acquire(blocking=False):
            return {"ok": False, "error": "Foreground input busy. Observe again."}
        try:
            return await self._dispatch(action)
        finally:
            _writer.release()

    async def _dispatch(self, action: StructuredAction) -> dict[str, Any]:
        a = action.action
        p = action.parameters
        t = action.target

        if a == ActionType.OBSERVE:
            return {"ok": True, "active_window": self.windows.get_active_window_title()}
        if a == ActionType.OPEN_APPLICATION and t.application:
            return self.windows.launch_application(t.application)
        if a == ActionType.CLICK and t.x is not None and t.y is not None:
            await self.mouse.click(t.x, t.y, button="left", count=1)
            return {"ok": True}
        if a == ActionType.DOUBLE_CLICK and t.x is not None and t.y is not None:
            await self.mouse.click(t.x, t.y, button="left", count=2)
            return {"ok": True}
        if a == ActionType.RIGHT_CLICK and t.x is not None and t.y is not None:
            await self.mouse.click(t.x, t.y, button="right", count=1)
            return {"ok": True}
        if a == ActionType.MOVE_MOUSE and t.x is not None and t.y is not None:
            await self.mouse.move_to(t.x, t.y)
            return {"ok": True}
        if a == ActionType.DRAG_AND_DROP and t.x is not None and t.y is not None:
            end_x = int(p.get("end_x", t.x))
            end_y = int(p.get("end_y", t.y))
            await self.mouse.drag_and_drop(t.x, t.y, end_x, end_y)
            return {"ok": True}
        if a == ActionType.SCROLL:
            await self.mouse.scroll(dy=int(p.get("dy", 0)), dx=int(p.get("dx", 0)))
            return {"ok": True}
        if a == ActionType.TYPE_TEXT:
            await self.keyboard.type_text(str(p.get("text", "")))
            return {"ok": True}
        if a == ActionType.PRESS_KEY:
            await self.keyboard.press_key(str(p.get("key", "")))
            return {"ok": True}
        if a == ActionType.KEYBOARD_SHORTCUT:
            await self.keyboard.shortcut(str(p.get("shortcut", "")))
            return {"ok": True}
        if a == ActionType.OPEN_URL:
            return self.browser.open_url(str(p.get("url", "")))
        if a == ActionType.CREATE_FOLDER and t.path:
            return self.files.create_folder(t.path)
        if a == ActionType.CREATE_FILE and t.path:
            return self.files.create_file(t.path, str(p.get("content", "")))
        if a == ActionType.READ_FILE and t.path:
            return self.files.read_file(t.path)
        if a == ActionType.EDIT_FILE and t.path:
            return self.files.edit_file(t.path, str(p.get("content", "")))
        if a == ActionType.RENAME_FILE and t.path and p.get("destination"):
            return self.files.rename_file(t.path, str(p["destination"]))
        if a == ActionType.MOVE_FILE and t.path and p.get("destination"):
            return self.files.move_file(t.path, str(p["destination"]))
        if a in {ActionType.COMPLETE_TASK, ActionType.STOP_TASK, ActionType.WAIT_FOR_ELEMENT}:
            return {"ok": True}

        return {"ok": False, "error": f"Action '{a.value}' missing required target or parameters."}
