"""Model-free, network-free emergency stop controller."""

from __future__ import annotations

import threading
from typing import Callable


class EmergencyStopController:
    """Immediately halts automation and releases held inputs."""

    def __init__(self) -> None:
        self._stopped = threading.Event()
        self._reason: str | None = None
        self._callbacks: list[Callable[[str], None]] = []

    @property
    def is_stopped(self) -> bool:
        return self._stopped.is_set()

    @property
    def reason(self) -> str | None:
        return self._reason

    def register_callback(self, fn: Callable[[str], None]) -> None:
        self._callbacks.append(fn)

    def trigger(self, reason: str = "Emergency stop activated") -> None:
        """Activate emergency stop synchronously without any network or AI calls."""
        self._reason = reason
        self._stopped.set()
        for fn in list(self._callbacks):
            try:
                fn(reason)
            except Exception:
                # Never let a cleanup callback block emergency stop propagation.
                pass

    def reset(self) -> None:
        self._stopped.clear()
        self._reason = None
