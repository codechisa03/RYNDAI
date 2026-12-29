"""Hybrid screen representation and short-term visual context memory."""

from __future__ import annotations

import base64
import io
from collections import deque
from typing import Any

from pydantic import BaseModel, Field

from backend.automation.mouse import MouseController
from backend.automation.windows import WindowManager
from backend.providers.router import ProviderRouter

from .recorder import RecordedFrame, ScreenRecorder


class VisibleElement(BaseModel):
    id: str
    type: str
    label: str
    bounds: list[int]
    enabled: bool = True
    confidence: float = 1.0


class ScreenContext(BaseModel):
    frame_id: int
    revision: int
    source_id: str
    session_id: str | None
    timestamp_ms: int
    geometry: tuple[int, int, int, int] | None
    active_application: str
    window_title: str
    screen_width: int
    screen_height: int
    dpi_scale: float = 1.0
    cursor_x: int = 0
    cursor_y: int = 0
    changed: bool = True
    visible_elements: list[VisibleElement] = Field(default_factory=list)
    ai_summary: str | None = None


class ScreenAnalyzer:
    """Maintains structured screen state and short-term visual change memory."""

    def __init__(
        self,
        recorder: ScreenRecorder,
        windows: WindowManager | None = None,
        mouse: MouseController | None = None,
        router: ProviderRouter | None = None,
    ) -> None:
        self.recorder = recorder
        self.windows = windows or WindowManager()
        self.mouse = mouse or MouseController()
        self.router = router
        self._history: deque[ScreenContext] = deque(maxlen=20)

    def _infer_app(self, title: str) -> str:
        lower = title.lower()
        for app in ("chrome", "edge", "notepad", "calculator", "code", "excel", "word", "powerpoint", "ryndai"):
            if app in lower:
                return app.title() if app != "code" else "VS Code"
        return "Desktop" if not title else title.split(" - ")[-1].strip()

    async def analyze_current(self, *, use_ai: bool = False, prompt: str = "Summarize the active screen.") -> ScreenContext:
        epoch = self.recorder.epoch
        frame: RecordedFrame = await asyncio.to_thread(self.recorder.capture_once, epoch)
        if epoch != self.recorder.epoch:
            raise PermissionError("Capture expired")
        scoped = frame.source_id != "desktop"
        title = "" if scoped else self.windows.get_active_window_title()
        cx, cy = (0, 0) if scoped else self.mouse.get_position()

        ctx = ScreenContext(
            frame_id=frame.frame_id,
            revision=frame.revision,
            source_id=frame.source_id,
            session_id=frame.session_id,
            timestamp_ms=frame.timestamp_ms,
            geometry=frame.geometry,
            active_application=self._infer_app(title),
            window_title=title,
            screen_width=frame.width,
            screen_height=frame.height,
            dpi_scale=frame.dpi_scale,
            cursor_x=cx,
            cursor_y=cy,
            changed=frame.changed,
            visible_elements=[],
        )

        if use_ai and self.router and frame.image is not None:
            try:
                provider = self.router.get_active()
                buf = io.BytesIO()
                frame.image.convert("RGB").save(buf, format="JPEG", quality=70)
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                resp = await provider.analyze_image(prompt, b64)
                ctx.ai_summary = resp.text
            except Exception as exc:
                ctx.ai_summary = f"AI analysis unavailable: {type(exc).__name__}"

        if epoch != self.recorder.epoch:
            raise PermissionError("Capture expired")
        self._history.append(ctx)
        return ctx

    def clear(self):
        self._history.clear()

    def recent_context(self, limit: int = 5) -> list[ScreenContext]:
        return list(self._history)[-limit:]

    def window_changed_recently(self) -> bool:
        if len(self._history) < 2:
            return False
        return self._history[-1].window_title != self._history[-2].window_title


import asyncio  # noqa: E402

