"""Screen capture, DPI scaling, and JPEG encoding."""

from __future__ import annotations

import base64
import ctypes
import io
import sys
from typing import Any

from PIL import Image, ImageGrab


def validate_frame(image: Image.Image) -> Image.Image:
    """Validate decoded pixels independently of their brightness."""
    if (not isinstance(image, Image.Image) or min(image.size) < 1
            or image.mode not in {"RGB", "RGBA", "L"}):
        raise OSError("Invalid capture frame")
    image.load()
    return image if image.mode == "RGB" else image.convert("RGB")


class ScreenCapture:
    """Captures active screen/region with DPI awareness."""

    def get_dpi_scale(self) -> float:
        if sys.platform != "win32":
            return 1.0
        try:
            user32 = ctypes.WinDLL("user32.dll")
            dpi = user32.GetDpiForSystem()
            return round(dpi / 96.0, 2) if dpi else 1.0
        except Exception:
            return 1.0

    def capture_window(self, hwnd: int):
        """Capture only the granted HWND. Never substitute a desktop crop."""
        from ctypes import wintypes
        if sys.platform != "win32" or not 0 < hwnd <= 0xffffffff:
            raise PermissionError("Invalid window")
        user = ctypes.WinDLL("user32.dll")
        handle = wintypes.HWND(hwnd)

        def bounds():
            rect = wintypes.RECT()
            pid = wintypes.DWORD()
            affinity = wintypes.DWORD()
            if (not user.IsWindowVisible(handle) or user.IsIconic(handle)
                    or not user.GetWindowThreadProcessId(handle, ctypes.byref(pid))
                    or not user.GetWindowDisplayAffinity(handle, ctypes.byref(affinity))
                    or affinity.value or not user.GetWindowRect(handle, ctypes.byref(rect))):
                raise PermissionError("Window unavailable")
            client = wintypes.RECT()
            origin = wintypes.POINT()
            if not user.GetClientRect(handle, ctypes.byref(client)) or not user.ClientToScreen(handle, ctypes.byref(origin)):
                raise PermissionError("Window client unavailable")
            outer = (rect.left, rect.top, rect.right, rect.bottom)
            inner = (origin.x, origin.y, origin.x + client.right, origin.y + client.bottom)
            return (outer, inner), pid.value, user.GetDpiForWindow(handle)

        boxes, pid, dpi = bounds()
        img = validate_frame(ImageGrab.grab(window=hwnd))
        if not dpi or bounds() != (boxes, pid, dpi):
            raise PermissionError("Window changed during capture")
        for box in boxes:
            if img.size == (box[2] - box[0], box[3] - box[1]):
                return img, box, dpi / 96, pid
        raise PermissionError("Unrecognized window capture size")

    def capture_image(self, bbox: tuple[int, int, int, int] | None = None) -> Image.Image:
        from .diagnostics import is_screen_locked, CaptureErrorCode, get_error_catalog

        if is_screen_locked():
            raise get_error_catalog()[CaptureErrorCode.SCREEN_LOCKED]
        return validate_frame(ImageGrab.grab(bbox=bbox, all_screens=True))

    def capture_jpeg_base64(
        self,
        bbox: tuple[int, int, int, int] | None = None,
        quality: int = 75,
        max_width: int = 1600,
    ) -> dict[str, Any]:
        img = self.capture_image(bbox=bbox)
        if img.width > max_width:
            ratio = max_width / img.width
            img = img.resize((max_width, max(1, round(img.height * ratio))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=quality)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return {
            "width": img.width,
            "height": img.height,
            "dpi_scale": self.get_dpi_scale(),
            "mime_type": "image/jpeg",
            "data_base64": b64,
        }
