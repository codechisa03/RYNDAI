import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from backend.agent.decision_engine import StructuredAction
from backend.automation.tool_registry import ToolRegistry


@pytest.mark.asyncio
async def test_foreground_writer_rejects_overlap_and_releases_on_cancel():
    started = asyncio.Event()

    async def hold(*args, **kwargs):
        started.set()
        await asyncio.Event().wait()

    first, second = ToolRegistry.__new__(ToolRegistry), ToolRegistry.__new__(ToolRegistry)
    first.mouse = SimpleNamespace(click=hold)
    second.keyboard = SimpleNamespace(type_text=AsyncMock())
    click = StructuredAction(task_id="a", step_id="1", action="click", target={"x": 3, "y": 4})
    typing = StructuredAction(task_id="b", step_id="2", action="type_text", parameters={"text": "x"})
    task = asyncio.create_task(first.execute(click))
    try:
        await asyncio.wait_for(started.wait(), 1)
        assert not (await second.execute(typing))["ok"]
        second.keyboard.type_text.assert_not_awaited()
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert (await second.execute(typing))["ok"]
    second.keyboard.type_text.assert_awaited_once_with("x")
