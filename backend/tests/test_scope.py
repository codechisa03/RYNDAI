import asyncio
import threading

import pytest
from PIL import Image

from backend.vision.recorder import ScreenRecorder
from backend.agent.session_controller import SessionController


class Synthetic:
    def capture_image(self, bbox=None):
        self.box = bbox
        return Image.new("RGB", (80, 60))

    def get_dpi_scale(self):
        return 1.25


def test_scope():
    capture = Synthetic()
    recorder = ScreenRecorder(capture=capture)
    recorder.bind_source(session_id="s", source_id="region", geometry=(-80, 0, 0, 60))
    frame = recorder.capture_once()
    assert capture.box == frame.geometry
    recorder.capture_once()
    assert recorder.latest_frame() is frame
    recorder.bind_source(session_id="t", source_id="win:123")
    assert recorder.latest_frame() is None
    with pytest.raises(PermissionError):
        recorder.capture_once()


@pytest.mark.asyncio
async def test_stop_discards_late_pixels():
    entered, release = threading.Event(), threading.Event()

    class Slow(Synthetic):
        def capture_image(self, bbox=None):
            entered.set()
            release.wait(2)
            return super().capture_image(bbox)

    recorder = ScreenRecorder(capture=Slow())
    task = asyncio.create_task(asyncio.to_thread(recorder.capture_once))
    assert await asyncio.to_thread(entered.wait, 1)
    await recorder.stop()
    release.set()
    with pytest.raises(PermissionError):
        await task
    assert recorder.latest_frame() is None


def test_consent():
    controller = SessionController()
    sid = controller.create(source_id="win:1").session_id
    receipt = controller.create_approval(sid, destination="a", payload={})
    controller.pause(sid)
    with pytest.raises(PermissionError):
        controller.resume(sid, new_destination="cloud")
    controller.resume(sid)
    assert not controller.consume_approval(receipt.approval_id, session_id=sid, destination="a", payload={})[0]
    with pytest.raises(PermissionError):
        controller.update(sid, source_id="desktop")


@pytest.mark.asyncio
async def test_cancel_mid_move_never_presses(monkeypatch):
    from backend.automation.mouse import MouseController
    from unittest.mock import Mock
    mouse = MouseController()
    mouse._user32 = Mock()
    active = True
    async def cancel(_):
        nonlocal active
        active = False
    monkeypatch.setattr(asyncio, "sleep", cancel)
    from backend.automation.dispatch import dispatch_guard
    token = dispatch_guard.set(lambda: active)
    try:
        with pytest.raises(PermissionError):
            await mouse.move_to(20, 10)
    finally:
        dispatch_guard.reset(token)
    mouse._user32.SetCursorPos.assert_called_once()
    mouse._user32.mouse_event.assert_not_called()
