"""Layered desktop perception coordinator."""

from __future__ import annotations

import time
import uuid
from typing import Any

from .accessibility import AccessibilityReader
from .capture import ScreenCapture
from .change_detector import ChangeDetector
from .frame_manager import FrameManager, FrameObservation


class PerceptionEngine:
    """Combines accessibility, change detection, and screen capture."""

    def __init__(self) -> None:
        self.capture = ScreenCapture()
        self.detector = ChangeDetector()
        self.frames = FrameManager(max_frames=3)
        self.accessibility = AccessibilityReader()

    def observe(self, *, include_screenshot: bool = True) -> dict[str, Any]:
        obs_id = f"obs_{uuid.uuid4().hex[:8]}"
        snap = self.accessibility.get_snapshot()
        result: dict[str, Any] = {
            "observation_id": obs_id,
            "active_window": snap["active_window"],
            "controls": snap["controls"],
            "dpi_scale": self.capture.get_dpi_scale(),
        }
        if include_screenshot:
            try:
                img = self.capture.capture_image()
                changed, diff = self.detector.has_changed(img)
                result["screen_changed"] = changed
                result["diff_score"] = diff
                if changed:
                    encoded = self.capture.capture_jpeg_base64()
                    self.frames.push(
                        FrameObservation(
                            observation_id=obs_id,
                            timestamp_ms=int(time.time() * 1000),
                            width=encoded["width"],
                            height=encoded["height"],
                            data_base64=encoded["data_base64"],
                            diff_score=diff,
                        )
                    )
                    result["screenshot"] = encoded
            except Exception as exc:
                result["capture_error"] = str(exc)
        return result
