import asyncio
from unittest.mock import Mock
import pytest

from backend.automation.mouse import MouseController

# Preserve the reader before the autouse desktop fixture replaces it.
read_position = MouseController.get_position

class Driver(MouseController):
    def __init__(self):
        super().__init__()
        self._user32 = Mock()
        self.at = (0, 0)
        self._user32.SetCursorPos.side_effect = self.move

    def move(self, x, y):
        self.at = x, y
        return True

    def get_position(self):
        return self.at


@pytest.mark.asyncio
async def test_takeover_during_drag_stops_and_releases(monkeypatch):
    driver = Driver()

    async def takeover(_):
        if driver._user32.mouse_event.called:
            driver.at = (-19, 10)

    monkeypatch.setattr(asyncio, "sleep", takeover)
    with pytest.raises(PermissionError):
        await driver.drag_and_drop(10, 12, 50, 20)
    assert driver._user32.SetCursorPos.call_args.args == (10, 12)
    assert [c.args[0] for c in driver._user32.mouse_event.call_args_list] == [2, 4]


@pytest.mark.asyncio
async def test_drift_in_motion_does_not_reclaim_pointer(monkeypatch):
    driver = Driver()

    async def drift(_):
        driver.at = (7, 8)

    monkeypatch.setattr(asyncio, "sleep", drift)
    with pytest.raises(PermissionError):
        await driver.move_to(30, 40)
    assert driver._user32.SetCursorPos.call_count == 1


def test_failed_read_is_not_desktop_origin():
    driver = Driver()
    driver._user32.GetCursorPos.return_value = 0
    with pytest.raises(PermissionError):
        read_position(driver)
