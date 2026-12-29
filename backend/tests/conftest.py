"""Keep unit and API tests off the physical desktop."""
import pytest
from PIL import Image
from unittest.mock import AsyncMock

@pytest.fixture(autouse=True)
def synthetic_desktop(monkeypatch):
    from backend.vision.capture import ScreenCapture
    from backend.automation.tool_registry import ToolRegistry
    from backend.automation.windows import WindowManager
    from backend.automation.mouse import MouseController
    monkeypatch.setattr(ScreenCapture, "capture_image", lambda self, bbox=None: Image.new("RGB", (320, 180)))
    monkeypatch.setattr(ScreenCapture, "capture_window", lambda self, hwnd: (Image.new("RGB", (320, 180)), (-320, 0, 0, 180), 1.25, 12))
    monkeypatch.setattr(WindowManager, "get_active_window_title", lambda self: "SlideDeck.pptx")
    monkeypatch.setattr(MouseController, "get_position", lambda self: (0, 0))
    monkeypatch.setattr(ToolRegistry, "release_all_inputs", lambda self: None)
    click = AsyncMock()
    monkeypatch.setattr(MouseController, "click", click)
    return click
