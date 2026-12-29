from unittest.mock import Mock
import pytest
from PIL import Image
from backend.vision.recorder import ScreenRecorder
from backend.vision.diagnostics import ResilientCaptureManager


@pytest.mark.parametrize("bad", [None, Image.new("RGB", (0, 5)), Image.new("F", (4, 4))])
def test_invalid_frames_never_publish(bad):
    source = Mock()
    source.capture_image.return_value = bad
    source.get_dpi_scale.return_value = 1
    recorder = ScreenRecorder(capture=source)
    with pytest.raises(OSError):
        recorder.capture_once()
    assert recorder.observation() is None


def test_dark_frame_survives_and_duplicate_is_not_encoded():
    source = Mock()
    source.get_dpi_scale.return_value = 1
    source.capture_image.return_value = Image.new("RGBA", (16, 9), (0, 0, 0, 255))
    recorder = ScreenRecorder(capture=source)
    assert recorder.capture_once().image.mode == "RGB"
    assert recorder.capture_once().image is None


@pytest.mark.asyncio
async def test_permission_denial_does_not_retry_or_switch(monkeypatch):
    monkeypatch.setattr("backend.vision.diagnostics.is_screen_locked", lambda: False)
    denied = Mock(side_effect=PermissionError("Denied"))
    alternate = Mock(return_value=Image.new("RGB", (4, 4)))
    mgr = ResilientCaptureManager(backends=[("first", denied), ("other", alternate)])
    with pytest.raises(PermissionError):
        await mgr.capture_with_fallback()
    denied.assert_called_once()
    alternate.assert_not_called()
