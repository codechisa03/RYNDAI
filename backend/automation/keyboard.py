"""Windows native keyboard control supporting Unicode and Tamil text."""

from __future__ import annotations

import asyncio
from .dispatch import check_input
import ctypes
import sys
from ctypes import wintypes

_INPUT_KEYBOARD = 1
_KEYEVENTF_KEYUP = 0x0002
_KEYEVENTF_UNICODE = 0x0004

_VK_MAP: dict[str, int] = {
    "backspace": 0x08,
    "tab": 0x09,
    "enter": 0x0D,
    "return": 0x0D,
    "shift": 0x10,
    "ctrl": 0x11,
    "control": 0x11,
    "alt": 0x12,
    "escape": 0x1B,
    "esc": 0x1B,
    "space": 0x20,
    "pageup": 0x21,
    "pagedown": 0x22,
    "end": 0x23,
    "home": 0x24,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "delete": 0x2E,
    "meta": 0x5B,
    "win": 0x5B,
}


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT), ("padding", ctypes.c_ubyte * 32)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUT_UNION)]


class KeyboardController:
    """Sends Unicode text (including Tamil) and key chords via Win32 SendInput."""

    def __init__(self) -> None:
        self._user32 = ctypes.WinDLL("user32.dll") if sys.platform == "win32" else None

    async def type_text(self, text: str, delay_s: float = 0.005) -> None:
        if not self._user32:
            return
        utf16 = text.encode("utf-16-le")
        for i in range(0, len(utf16), 2):
            check_input()
            code_unit = int.from_bytes(utf16[i : i + 2], "little")
            self._send_unicode_unit(code_unit, key_up=False)
            self._send_unicode_unit(code_unit, key_up=True)
            if delay_s > 0:
                await asyncio.sleep(delay_s)

    async def press_key(self, key: str) -> None:
        if not self._user32:
            return
        vk = self._resolve_vk(key)
        check_input()
        self._send_vk(vk, key_up=False)
        try:
            await asyncio.sleep(0.02)
        finally:
            self._send_vk(vk, key_up=True)

    async def shortcut(self, chord: str) -> None:
        if not self._user32:
            return
        parts = [p.strip().lower() for p in chord.split("+") if p.strip()]
        vks = [self._resolve_vk(p) for p in parts]
        held = []
        try:
            for vk in vks:
                check_input()
                self._send_vk(vk, key_up=False)
                held.append(vk)
            await asyncio.sleep(0.03)
        finally:
            for vk in reversed(held):
                self._send_vk(vk, key_up=True)

    def release_modifiers(self) -> None:
        if not self._user32:
            return
        for mod in ("ctrl", "shift", "alt", "meta"):
            self._send_vk(_VK_MAP[mod], key_up=True)

    def _resolve_vk(self, key: str) -> int:
        lower = key.strip().lower()
        if lower in _VK_MAP:
            return _VK_MAP[lower]
        if len(lower) == 1 and lower.isalnum():
            return ord(lower.upper())
        raise ValueError(f"Unsupported key '{key}'")

    def _send_vk(self, vk: int, *, key_up: bool) -> None:
        flags = _KEYEVENTF_KEYUP if key_up else 0
        inp = _INPUT(type=_INPUT_KEYBOARD, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags, time=0, dwExtraInfo=0)))
        self._user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))

    def _send_unicode_unit(self, code_unit: int, *, key_up: bool) -> None:
        flags = _KEYEVENTF_UNICODE | (_KEYEVENTF_KEYUP if key_up else 0)
        inp = _INPUT(type=_INPUT_KEYBOARD, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=code_unit, dwFlags=flags, time=0, dwExtraInfo=0)))
        self._user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))
