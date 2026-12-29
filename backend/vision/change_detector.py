"""Frame deduplication and changed-region detection."""

from __future__ import annotations

import numpy as np
from PIL import Image


class ChangeDetector:
    """Detects whether a screen frame changed enough to warrant processing."""

    def __init__(self, threshold: float = 1.5) -> None:
        self.threshold = threshold
        self._last_gray: np.ndarray | None = None

    def has_changed(self, image: Image.Image) -> tuple[bool, float]:
        gray = np.asarray(image.convert("L").resize((320, 180)), dtype=np.float32)
        if self._last_gray is None:
            self._last_gray = gray
            return True, 100.0
        diff = float(np.mean(np.abs(gray - self._last_gray)))
        if diff >= self.threshold:
            self._last_gray = gray
            return True, diff
        return False, diff
