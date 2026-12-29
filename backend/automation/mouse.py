"""Windows native mouse control with speed profiles and smooth movement."""

from __future__ import annotations

import asyncio
from .dispatch import check_input
import ctypes
import sys
from ctypes import wintypes
from enum import Enum


class ActionSpeed(str, Enum):
    DELIBERATE = "DELIBERATE"
    BALANCED = "BALANCED"
    FAST = "FAST"


_SPEED_DELAY_S = {
    ActionSpeed.DELIBERATE: 0.018,
    ActionSpeed.BALANCED: 0.008,
    ActionSpeed.FAST: 0.002,
}

_MOUSEEVENTF_LEFTDOWN = 0x0002
_MOUSEEVENTF_LEFTUP = 0x0004
_MOUSEEVENTF_RIGHTDOWN = 0x0008
_MOUSEEVENTF_RIGHTUP = 0x0010
_MOUSEEVENTF_WHEEL = 0x0800
_MOUSEEVENTF_HWHEEL = 0x01000


class MouseController:
    """Controls mouse cursor and clicks using Win32 APIs."""

    def __init__(self, speed: ActionSpeed = ActionSpeed.BALANCED) -> None:
        self.speed = speed
        self._user32 = ctypes.WinDLL("user32.dll") if sys.platform == "win32" else None

    def get_position(self) -> tuple[int, int]:
        if not self._user32:
            return (0, 0)
        pt = wintypes.POINT()
        if not self._user32.GetCursorPos(ctypes.byref(pt)):
            raise PermissionError("Pointer position unavailable")
        return (pt.x, pt.y)

    async def move_to(self, x: int, y: int, steps: int = 10) -> None:
        if not self._user32:
            return
        if steps < 1:
            raise ValueError("Expected a positive step count")
        check_input()
        start_x, start_y = self.get_position()
        step_delay = _SPEED_DELAY_S[self.speed]
        for i in range(1, max(1, steps) + 1):
            nx = int(start_x + (x - start_x) * (i / steps))
            ny = int(start_y + (y - start_y) * (i / steps))
            check_input()
            if not self._user32.SetCursorPos(nx, ny):
                raise PermissionError("Pointer movement failed")
            await asyncio.sleep(step_delay)
            check_input()
            if self.get_position() != (nx, ny):
                raise PermissionError("Pointer moved")

    async def click(self, x: int, y: int, button: str = "left", count: int = 1) -> None:
        await self.move_to(x, y)
        if not self._user32:
            return
        down_flag = _MOUSEEVENTF_RIGHTDOWN if button == "right" else _MOUSEEVENTF_LEFTDOWN
        up_flag = _MOUSEEVENTF_RIGHTUP if button == "right" else _MOUSEEVENTF_LEFTUP
        for _ in range(count):
            check_input()
            if self.get_position() != (x, y):
                raise PermissionError("Pointer moved")
            self._user32.mouse_event(down_flag, 0, 0, 0, 0)
            self._user32.mouse_event(up_flag, 0, 0, 0, 0)
            await asyncio.sleep(0.03)

    async def drag_and_drop(
        self, start_x: int, start_y: int, end_x: int, end_y: int, steps: int = 16
    ) -> None:
        await self.move_to(start_x, start_y, steps=max(4, steps // 2))
        check_input()
        if not self._user32 or self.get_position() != (start_x, start_y):
            raise PermissionError("Pointer moved")
        self._user32.mouse_event(_MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        try:
            await asyncio.sleep(0.04)
            check_input()
            if self.get_position() != (start_x, start_y):
                raise PermissionError("Pointer moved")
            await self.move_to(end_x, end_y, steps=steps)
            await asyncio.sleep(0.03)
            check_input()
            if self.get_position() != (end_x, end_y):
                raise PermissionError("Pointer moved")
        finally:
            self._user32.mouse_event(_MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)

    async def scroll(self, dy: int = 0, dx: int = 0) -> None:
        if not self._user32:
            return
        check_input()
        if dy:
            self._user32.mouse_event(_MOUSEEVENTF_WHEEL, 0, 0, dy, 0)
        check_input()
        if dx:
            self._user32.mouse_event(_MOUSEEVENTF_HWHEEL, 0, 0, dx, 0)

    def release_all(self) -> None:
        """Release any held mouse buttons during emergency stop or takeover."""
        if not self._user32:
            return
        self._user32.mouse_event(_MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
        self._user32.mouse_event(_MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)
