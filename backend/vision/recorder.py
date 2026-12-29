"""Asynchronous continuous screen capture and latest-frame recorder."""

from __future__ import annotations

import asyncio
import time
import threading
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Any

from PIL import Image

from .capture import ScreenCapture, validate_frame
from .change_detector import ChangeDetector


class ObservationProfile(str, Enum):
    ECONOMY = "ECONOMY"
    BALANCED = "BALANCED"
    REAL_TIME = "REAL_TIME"


_PROFILE_INTERVAL_S = {
    ObservationProfile.ECONOMY: 0.5,     # ~2 FPS max
    ObservationProfile.BALANCED: 0.12,   # ~8 FPS target
    ObservationProfile.REAL_TIME: 0.04,  # ~25 FPS target
}


@dataclass
class RecordedFrame:
    frame_id: int
    timestamp_ms: int
    width: int
    height: int
    dpi_scale: float
    diff_score: float
    changed: bool
    session_id: str | None = None
    revision: int = 0
    source_id: str = "desktop"
    geometry: tuple[int, int, int, int] | None = None
    image: Image.Image | None = None


class ScreenRecorder:
    """Continuously captures one source, retaining only the latest changed frame."""

    def __init__(
        self,
        max_frames: int = 1,
        profile: ObservationProfile = ObservationProfile.BALANCED,
        capture: ScreenCapture | None = None,
    ) -> None:
        self.profile = profile
        self.capture = capture or ScreenCapture()
        self.detector = ChangeDetector(threshold=1.5)
        self._buffer: deque[RecordedFrame] = deque(maxlen=1)
        self._lock = threading.RLock()
        self._worker = threading.Lock()
        self._epoch = 0
        self._closed = False
        self._pid = None
        self._running = False
        self._task: asyncio.Task[None] | None = None
        self._revision = 0
        self._observation = None
        self._frame_seq = 0
        self._total_captured = 0
        self._changed_count = 0
        self._total_proc_ms = 0.0
        self._started_at = 0.0
        self._session_id: str | None = None
        self._source_id: str = "desktop"
        self._geometry: tuple[int, int, int, int] | None = None

    def bind_source(
        self,
        *,
        session_id: str | None,
        source_id: str,
        revision: int = 0,
        geometry: tuple[int, int, int, int] | None = None,
    ) -> None:
        with self._lock:
            self.clear_buffer()
            self._pid = None
            self._revision = revision
            self._session_id = session_id
            self._source_id = source_id
            self._geometry = geometry
            self._closed = False

    @property
    def is_recording(self) -> bool:
        return self._running

    def start(self) -> None:
        if self._running:
            return
        self._closed = False
        self._running = True
        self._started_at = time.perf_counter()
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        with self._lock:
            self._running = False
            self._closed = True
            self.clear_buffer()
            task, self._task = self._task, None
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    def clear_buffer(self) -> None:
        with self._lock:
            self._epoch += 1
            self._buffer.clear()
            self._observation = None
            self.detector = ChangeDetector(threshold=1.5)

    @property
    def epoch(self) -> int:
        return self._epoch

    def latest_frame(self) -> RecordedFrame | None:
        with self._lock:
            return self._buffer[-1] if self._buffer else None

    def observation(self):
        """Latest metadata, including unchanged frames. Never retain a second image."""
        with self._lock:
            return self._observation

    def recent_frames(self, limit: int = 5) -> list[RecordedFrame]:
        frame = self.latest_frame()
        return [frame] if limit > 0 and frame else []

    def capture_once(self, epoch: int | None = None) -> RecordedFrame:
        if epoch is None:
            epoch = self._epoch
        with self._worker:
            with self._lock:
                if self._closed or epoch != self._epoch:
                    raise PermissionError("Capture expired")
                source, box = self._source_id, self._geometry
            t0 = time.perf_counter()
            pid = scale = None
            if source.startswith("win:") and source[4:].isascii() and source[4:].isdigit() and hasattr(self.capture, "capture_window"):
                img, box, scale, pid = self.capture.capture_window(int(source[4:]))
            elif source == "desktop" and box is None:
                img = self.capture.capture_image()
            elif source == "region" and box and box[2] > box[0] and box[3] > box[1]:
                img = validate_frame(self.capture.capture_image(bbox=box))
                if img.size != (box[2] - box[0], box[3] - box[1]):
                    raise PermissionError("Region changed")
            else:
                raise PermissionError("Unsupported capture scope")
            img = validate_frame(img)
            with self._lock:
                if self._closed or epoch != self._epoch:
                    raise PermissionError("Capture expired")
                if self._pid is not None and pid != self._pid:
                    raise PermissionError("Window owner changed")
                self._pid = pid
                if box != self._geometry:
                    self.detector = ChangeDetector()
                    self._geometry = box
                return self._publish(img, t0, scale)

    def _publish(self, img: Image.Image, t0: float, scale: float | None) -> RecordedFrame:
        changed, diff = self.detector.has_changed(img)
        self._frame_seq += 1
        self._total_captured += 1
        if changed:
            self._changed_count += 1
        frame = RecordedFrame(
            frame_id=self._frame_seq,
            timestamp_ms=int(time.time() * 1000),
            width=img.width,
            height=img.height,
            dpi_scale=scale or self.capture.get_dpi_scale(),
            diff_score=diff,
            changed=changed,
            revision=self._revision,
            session_id=self._session_id,
            source_id=self._source_id,
            geometry=self._geometry or (0, 0, img.width, img.height),
            image=img if changed else None,
        )
        if changed:
            self._buffer.append(frame)
        self._observation = (f"obs_{frame.frame_id}", self._pid, frame.geometry, t0)
        self._total_proc_ms += (time.perf_counter() - t0) * 1000.0
        return frame

    def metrics(self) -> dict[str, Any]:
        elapsed = max(0.001, time.perf_counter() - self._started_at) if self._started_at else 0.001
        return {
            "recording": self._running,
            "profile": self.profile.value,
            "buffered_frames": len(self._buffer),
            "total_captured": self._total_captured,
            "changed_frames": self._changed_count,
            "avg_frame_ms": round(self._total_proc_ms / max(1, self._total_captured), 2),
            "measured_fps": round(self._total_captured / elapsed, 2) if self._started_at else 0.0,
        }

    async def _loop(self) -> None:
        while self._running:
            interval = _PROFILE_INTERVAL_S[self.profile]
            started = time.perf_counter()
            epoch = self._epoch
            try:
                await asyncio.to_thread(self.capture_once, epoch)
            except Exception:
                if epoch != self._epoch:
                    continue
                self._running = False
                self._closed = True
                self.clear_buffer()
                return
            await asyncio.sleep(max(0, interval - (time.perf_counter() - started)))

