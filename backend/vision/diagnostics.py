"""Classified screen-capture diagnostics, Windows OS checks, and resilient fallback chain."""

from __future__ import annotations

import asyncio
import ctypes
import sys
from ctypes import wintypes
from enum import Enum
from typing import Any, Callable

from PIL import Image

from .capture import validate_frame

from backend.security.redaction import redact_secrets


class CaptureErrorCode(str, Enum):
    PERMISSION_DENIED = "PERMISSION_DENIED"
    NO_SOURCE = "NO_SOURCE"
    SOURCE_LOST = "SOURCE_LOST"
    BACKEND_FAILED = "BACKEND_FAILED"
    FRAME_TIMEOUT = "FRAME_TIMEOUT"
    ELEVATED_TARGET = "ELEVATED_TARGET"
    PROTECTED_CONTENT = "PROTECTED_CONTENT"
    SCREEN_LOCKED = "SCREEN_LOCKED"
    NO_VISION_MODEL = "NO_VISION_MODEL"
    PROVIDER_REJECTED = "PROVIDER_REJECTED"


class CaptureErrorInfo(Exception):
    """Structured, user-actionable screen capture error with EN + TA copy."""

    def __init__(
        self,
        reason: CaptureErrorCode,
        message_en: str,
        message_ta: str,
        next_action_en: str,
        next_action_ta: str,
        detail: str = "",
    ) -> None:
        super().__init__(message_en)
        self.reason = reason
        self.message_en = message_en
        self.message_ta = message_ta
        self.next_action_en = next_action_en
        self.next_action_ta = next_action_ta
        self.redacted_detail = redact_secrets(detail)


_CATALOG: dict[CaptureErrorCode, CaptureErrorInfo] = {
    CaptureErrorCode.PERMISSION_DENIED: CaptureErrorInfo(
        CaptureErrorCode.PERMISSION_DENIED,
        "Screen capture permission was denied.",
        "திரைப் பதிவு அனுமதி மறுக்கப்பட்டது.",
        "Check the selected source and sharing permission.",
        "தேர்ந்தெடுத்த திரையையும் பகிர்வு அனுமதியையும் சரிபார்க்கவும்.",
    ),
    CaptureErrorCode.NO_SOURCE: CaptureErrorInfo(
        CaptureErrorCode.NO_SOURCE,
        "No screen or window is selected for capture.",
        "திரை அல்லது சாளரம் எதுவும் தேர்ந்தெடுக்கப்படவில்லை.",
        "Choose a screen or window to share.",
        "பகிர வேண்டிய திரையைத் தேர்ந்தெடுக்கவும்.",
    ),
    CaptureErrorCode.SOURCE_LOST: CaptureErrorInfo(
        CaptureErrorCode.SOURCE_LOST,
        "The selected monitor or window was disconnected or minimized.",
        "தேர்ந்தெடுக்கப்பட்ட திரை அல்லது சாளரம் துண்டிக்கப்பட்டது அல்லது சிறிதாக்கப்பட்டது.",
        "Restore the window or choose another screen.",
        "சாளரத்தைத் திறக்கவும் அல்லது வேறு திரையைத் தேர்ந்தெடுக்கவும்.",
    ),
    CaptureErrorCode.BACKEND_FAILED: CaptureErrorInfo(
        CaptureErrorCode.BACKEND_FAILED,
        "Windows screen capture could not start.",
        "Windows திரைப் பதிவு தொடங்க முடியவில்லை.",
        "Check screen capture permission in Windows Settings and try again.",
        "Windows Settings-இல் திரைப் பதிவு அனுமதியைச் சரிபார்த்து மீண்டும் முயற்சிக்கவும்.",
    ),
    CaptureErrorCode.FRAME_TIMEOUT: CaptureErrorInfo(
        CaptureErrorCode.FRAME_TIMEOUT,
        "Timed out waiting for a screen frame.",
        "திரைப் படம் கிடைக்க தாமதமாகிவிட்டது.",
        "Click Try again or switch to a different capture source.",
        "மீண்டும் முயற்சிக்கவும் அல்லது வேறு திரையைத் தேர்ந்தெடுக்கவும்.",
    ),
    CaptureErrorCode.ELEVATED_TARGET: CaptureErrorInfo(
        CaptureErrorCode.ELEVATED_TARGET,
        "The app you are looking at is running as administrator.",
        "நீங்கள் பார்க்கும் செயலி Administrator அனுமதியுடன் இயங்குகிறது.",
        "Choose a standard window that you can share.",
        "பகிரக்கூடிய சாதாரண சாளரத்தைத் தேர்ந்தெடுக்கவும்.",
    ),
    CaptureErrorCode.PROTECTED_CONTENT: CaptureErrorInfo(
        CaptureErrorCode.PROTECTED_CONTENT,
        "This window contains protected (DRM) content that Windows blocks from capture.",
        "இந்தச் சாளரத்தில் பாதுகாக்கப்பட்ட (DRM) உள்ளடக்கம் உள்ளது; Windows இதைத் தடுக்கிறது.",
        "Switch to a non-protected window and try again.",
        "பாதுகாக்கப்படாத வேறு சாளரத்திற்கு மாறி மீண்டும் முயற்சிக்கவும்.",
    ),
    CaptureErrorCode.SCREEN_LOCKED: CaptureErrorInfo(
        CaptureErrorCode.SCREEN_LOCKED,
        "The Windows session is locked or on a secure desktop.",
        "Windows திரை பூட்டப்பட்டுள்ளது அல்லது பாதுகாப்பான திரையில் உள்ளது.",
        "Unlock your PC and try again.",
        "கணினியை unlock செய்து மீண்டும் முயற்சிக்கவும்.",
    ),
    CaptureErrorCode.NO_VISION_MODEL: CaptureErrorInfo(
        CaptureErrorCode.NO_VISION_MODEL,
        "The selected AI model cannot read images.",
        "தேர்ந்தெடுக்கப்பட்ட AI மாடல் படங்களைப் பார்க்க முடியாது.",
        "Choose a vision-capable model in Settings.",
        "Settings-இல் Vision வசதி உள்ள மாடலைத் தேர்ந்தெடுக்கவும்.",
    ),
    CaptureErrorCode.PROVIDER_REJECTED: CaptureErrorInfo(
        CaptureErrorCode.PROVIDER_REJECTED,
        "The AI provider rejected the screenshot (size, format, or key issue).",
        "AI சேவை உங்கள் திரைப் படத்தை ஏற்கவில்லை (அளவு, வடிவம் அல்லது API key பிழை).",
        "Check your API key, model, and network in Settings.",
        "Settings-இல் API key மற்றும் மாடலைச் சரிபார்க்கவும்.",
    ),
}


def get_error_catalog() -> dict[CaptureErrorCode, CaptureErrorInfo]:
    return dict(_CATALOG)


def is_screen_locked() -> bool:
    """Return True if the Windows input desktop is locked or on a UAC secure desktop."""
    if sys.platform != "win32":
        return False
    try:
        u32 = ctypes.WinDLL("user32.dll", use_last_error=True)
        desk = u32.OpenInputDesktop(0, False, 0x0001)
        if not desk:
            return True
        u32.CloseDesktop(desk)
        return False
    except Exception:
        return False


def is_target_elevated() -> bool:
    """Return True if the foreground window belongs to an elevated process."""
    if sys.platform != "win32":
        return False
    try:
        u32 = ctypes.WinDLL("user32.dll")
        k32 = ctypes.WinDLL("kernel32.dll")
        adv = ctypes.WinDLL("advapi32.dll")
        hwnd = u32.GetForegroundWindow()
        if not hwnd:
            return False
        pid = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return False
        h_proc = k32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h_proc:
            return ctypes.get_last_error() == 5  # ERROR_ACCESS_DENIED => elevated
        try:
            h_tok = wintypes.HANDLE()
            if not adv.OpenProcessToken(h_proc, 0x0008, ctypes.byref(h_tok)):  # TOKEN_QUERY
                return False
            try:
                elev = wintypes.DWORD()
                ret_len = wintypes.DWORD()
                if adv.GetTokenInformation(h_tok, 20, ctypes.byref(elev), ctypes.sizeof(elev), ctypes.byref(ret_len)):
                    return bool(elev.value)
                return False
            finally:
                k32.CloseHandle(h_tok)
        finally:
            k32.CloseHandle(h_proc)
    except Exception:
        return False


def classify_capture_exception(exc: BaseException) -> CaptureErrorInfo:
    if isinstance(exc, CaptureErrorInfo):
        return exc
    msg = f"{type(exc).__name__}: {exc}".lower()
    if isinstance(exc, TimeoutError) or "timeout" in msg or "timed out" in msg:
        base = _CATALOG[CaptureErrorCode.FRAME_TIMEOUT]
    elif "no vision" in msg or "vision support" in msg or "does not support image" in msg:
        base = _CATALOG[CaptureErrorCode.NO_VISION_MODEL]
    elif "413" in msg or "provider rejected" in msg or "invalid_image" in msg or "payload" in msg:
        base = _CATALOG[CaptureErrorCode.PROVIDER_REJECTED]
    elif "elevated" in msg or "administrator" in msg:
        base = _CATALOG[CaptureErrorCode.ELEVATED_TARGET]
    elif "locked" in msg or "secure desktop" in msg:
        base = _CATALOG[CaptureErrorCode.SCREEN_LOCKED]
    elif "drm" in msg or "protected" in msg:
        base = _CATALOG[CaptureErrorCode.PROTECTED_CONTENT]
    elif "disconnected" in msg or "unplugged" in msg or "minimized" in msg or "source_lost" in msg:
        base = _CATALOG[CaptureErrorCode.SOURCE_LOST]
    elif "no source" in msg or "no_source" in msg:
        base = _CATALOG[CaptureErrorCode.NO_SOURCE]
    elif isinstance(exc, PermissionError):
        base = _CATALOG[CaptureErrorCode.PERMISSION_DENIED]
    else:
        base = _CATALOG[CaptureErrorCode.BACKEND_FAILED]

    return CaptureErrorInfo(
        base.reason,
        base.message_en,
        base.message_ta,
        base.next_action_en,
        base.next_action_ta,
        detail=f"{type(exc).__name__}: {exc}",
    )


class ResilientCaptureManager:
    """Runs capture backends with fallback chain, monitor reconciliation, and bounded retries."""

    def __init__(
        self,
        backends: list[tuple[str, Callable[[], Image.Image]]] | None = None,
        max_retries: int = 3,
        backoff_s: float = 0.1,
    ) -> None:
        self.backends = backends if backends is not None else self._default_backends()
        self.max_retries = min(3, max(1, max_retries))
        self.backoff_s = max(0.0, backoff_s)
        self.selected_monitor_id: str | None = None

    @staticmethod
    def _default_backends() -> list[tuple[str, Callable[[], Image.Image]]]:
        # Callers must supply readers bound to the same authorized source.
        return []

    def reconcile_monitors(self, available_ids: list[str]) -> bool:
        if not available_ids:
            self.selected_monitor_id = None
            return False
        if self.selected_monitor_id not in available_ids:
            self.selected_monitor_id = None
            return True
        return False

    async def health_check(self) -> dict[str, Any]:
        if not self.backends:
            return {"ok": False, "reason": CaptureErrorCode.NO_SOURCE.value}
        if is_screen_locked():
            return {"ok": False, "reason": CaptureErrorCode.SCREEN_LOCKED.value}
        if is_target_elevated():
            return {"ok": False, "reason": CaptureErrorCode.ELEVATED_TARGET.value}
        return {"ok": True, "backends": [name for name, _ in self.backends]}

    async def capture_with_fallback(self) -> tuple[Image.Image, str]:
        if not self.backends:
            raise PermissionError("No source authorized")
        if is_screen_locked():
            raise _CATALOG[CaptureErrorCode.SCREEN_LOCKED]
        last_exc: BaseException | None = None
        for attempt in range(self.max_retries):
            for name, fn in self.backends:
                try:
                    img = await asyncio.to_thread(fn)
                    return validate_frame(img), name
                except (PermissionError, CaptureErrorInfo):
                    raise
                except Exception as exc:
                    last_exc = exc
            if attempt + 1 < self.max_retries and self.backoff_s > 0:
                await asyncio.sleep(self.backoff_s * (attempt + 1))

        if is_target_elevated():
            raise _CATALOG[CaptureErrorCode.ELEVATED_TARGET]
        raise classify_capture_exception(last_exc or RuntimeError("All capture backends failed."))
