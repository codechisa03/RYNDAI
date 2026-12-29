"""Bounded frame queue that discards stale frames."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any


@dataclass
class FrameObservation:
    observation_id: str
    timestamp_ms: int
    width: int
    height: int
    data_base64: str
    diff_score: float


class FrameManager:
    """Maintains a bounded queue of recent screen frames, dropping stale ones."""

    def __init__(self, max_frames: int = 3) -> None:
        self._queue: deque[FrameObservation] = deque(maxlen=max_frames)

    def push(self, frame: FrameObservation) -> None:
        self._queue.append(frame)

    def latest(self) -> FrameObservation | None:
        return self._queue[-1] if self._queue else None

    def clear(self) -> None:
        self._queue.clear()

    def size(self) -> int:
        return len(self._queue)
