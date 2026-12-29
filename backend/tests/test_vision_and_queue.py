"""Tests and benchmarks for real-time screen recorder, analyzer, and multi-task queue."""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path

import httpx
import pytest

from backend.agent.intent import build_contextual_prompt
from backend.agent.task_queue import TaskQueue
from backend.automation.windows import resolve_app_name
from backend.config import Settings
from backend.main import create_app
from backend.memory.scratch import EphemeralScratchWorkspace
from backend.overlay.multi_cursor import plan_multi_cursor_drawing
from backend.security.emergency_stop import EmergencyStopController
from backend.vision.analyzer import ScreenAnalyzer
from backend.vision.recorder import ObservationProfile, ScreenRecorder


@pytest.mark.asyncio
async def test_screen_recorder_ring_buffer_and_benchmark() -> None:
    recorder = ScreenRecorder(max_frames=5, profile=ObservationProfile.REAL_TIME)
    recorder.start()
    await asyncio.sleep(0.35)
    await recorder.stop()

    metrics = recorder.metrics()
    assert not metrics["recording"]
    assert metrics["buffered_frames"] <= 5
    assert metrics["total_captured"] >= 1
    assert metrics["measured_fps"] > 0.0
    print(f"\n[Benchmark] ScreenRecorder metrics: {metrics}")


@pytest.mark.asyncio
async def test_screen_analyzer_structured_context() -> None:
    recorder = ScreenRecorder(max_frames=3)
    analyzer = ScreenAnalyzer(recorder=recorder)
    ctx = await analyzer.analyze_current(use_ai=False)
    assert ctx.frame_id >= 1
    assert ctx.screen_width > 0
    assert ctx.screen_height > 0
    assert len(analyzer.recent_context()) == 1


@pytest.mark.asyncio
async def test_task_queue_executes_multiple_tasks_sequentially() -> None:
    estop = EmergencyStopController()
    queue = TaskQueue(estop)
    executed: list[str] = []

    async def runner(qtask):
        await asyncio.sleep(0.02)
        executed.append(qtask.objective)
        return f"done:{qtask.objective}"

    queue.start(runner)
    t1 = await queue.enqueue("Task 1: Observe screen")
    t2 = await queue.enqueue("Task 2: Analyze window")
    t3 = await queue.enqueue("Task 3: Summarize")
    await asyncio.sleep(0.15)
    await queue.stop()

    assert executed == [
        "Task 1: Observe screen",
        "Task 2: Analyze window",
        "Task 3: Summarize",
    ]
    assert t1.status == "completed"
    assert t2.status == "completed"
    assert t3.status == "completed"


@pytest.mark.asyncio
async def test_vision_and_queue_api_endpoints(tmp_path: Path) -> None:
    db_path = tmp_path / "vq_test.db"
    settings = Settings(
        db_url=f"sqlite+aiosqlite:///{db_path.as_posix()}",
        session_token="vq-token-" + uuid.uuid4().hex,
    )
    app = create_app(settings)
    headers = {"Authorization": f"Bearer {settings.session_token}"}

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
            assert (await client.get("/api/v1/vision/observe", headers=headers)).status_code == 409
            assert (await client.post("/api/v1/vision/record/start", headers=headers)).status_code == 409
            grant = (await client.post("/api/v1/sessions", headers=headers, json={"source_id": "win:123"})).json()
            obs = await client.get("/api/v1/vision/observe", headers=headers)
            assert obs.status_code == 200
            data = obs.json()
            assert data["frame_id"] >= 1
            assert data["screen_width"] == 320
            frame = app.state.ryndai.recorder.latest_frame()
            assert frame.session_id == grant["session_id"]
            assert data["revision"] == grant["revision"]
            assert data["source_id"] == "win:123"
            assert frame.geometry == (-320, 0, 0, 180)
            assert frame.dpi_scale == 1.25
            assert (await client.get("/api/v1/vision/observe?use_ai=true", headers=headers)).status_code == 403

            start_res = await client.post("/api/v1/vision/record/start?profile=BALANCED", headers=headers)
            assert start_res.status_code == 200
            await asyncio.sleep(0.2)
            stop_res = await client.post("/api/v1/vision/record/stop", headers=headers)
            assert stop_res.status_code == 200
            assert stop_res.json()["recording"] is False

            q_res = await client.post("/api/v1/tasks/queue", json={"objective": "Check screen"}, headers=headers)
            assert q_res.status_code == 200
            assert "task_id" in q_res.json()
            await asyncio.sleep(0.1)
            await app.state.ryndai.task_queue.stop()
            sid = grant["session_id"]
            paused = await client.post(f"/api/v1/sessions/{sid}/pause", headers=headers)
            assert paused.status_code == 200
            assert (await client.get("/api/v1/vision/observe", headers=headers)).status_code == 409
            assert (await client.post("/api/v1/tasks", headers=headers,
                json={"objective": "Observe", "include_screenshot": True})).status_code == 409
            assert not app.state.ryndai.analyzer.recent_context()
            denied = await client.post(f"/api/v1/sessions/{sid}/resume", headers=headers,
                json={"new_source_id": "desktop"})
            assert denied.status_code == 403
            resumed = await client.post(f"/api/v1/sessions/{sid}/resume", headers=headers, json={})
            assert resumed.status_code == 200
            fresh = await client.get("/api/v1/vision/observe", headers=headers)
            assert fresh.json()["revision"] == resumed.json()["revision"]
            assert fresh.json()["frame_id"] > data["frame_id"]


def test_multilingual_contextual_prompt_enriches_tamil_and_tanglish() -> None:
    obs = {
        "observation_id": "obs_42",
        "active_application": "Chrome",
        "window_title": "Google - Chrome",
        "screen_width": 1920,
        "screen_height": 1080,
        "cursor_x": 500,
        "cursor_y": 300,
        "visible_elements": [{"id": "el_1"}],
    }
    res_ta = build_contextual_prompt("Chrome திற மற்றும் தேடு", obs)
    assert res_ta["language"] == "ta-en"
    assert "open" in res_ta["action_hints"]
    assert "search" in res_ta["action_hints"]
    assert res_ta["screen_context"]["active_application"] == "Chrome"
    assert res_ta["screen_context"]["visible_elements_count"] == 1


def test_app_resolution_and_multi_cursor_elephant() -> None:
    assert resolve_app_name("Anti-Virus") == "antivirus"
    assert resolve_app_name("Windows Defender") == "antivirus"
    assert resolve_app_name("VS Code") == "vscode"

    drawing = plan_multi_cursor_drawing("draw an elephant", center_x=500, center_y=400)
    assert drawing.subject == "elephant"
    parts = {s.part for s in drawing.strokes}
    assert {"head_and_trunk", "body_and_legs", "tail"} <= parts
    assert len(drawing.strokes) >= 3


@pytest.mark.asyncio
async def test_overlay_draw_endpoint(tmp_path: Path) -> None:
    db_path = tmp_path / "draw_test.db"
    settings = Settings(
        db_url=f"sqlite+aiosqlite:///{db_path.as_posix()}",
        session_token="draw-token-" + uuid.uuid4().hex,
    )
    app = create_app(settings)
    headers = {"Authorization": f"Bearer {settings.session_token}"}
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
            res = await client.post("/api/v1/overlay/draw?subject=elephant", headers=headers)
            assert res.status_code == 200
            body = res.json()
            assert body["subject"] == "elephant"
            assert len(body["strokes"]) == 3


def test_ephemeral_scratch_workspace_auto_deletes() -> None:
    ws = EphemeralScratchWorkspace("task_web_01")
    ws.remember("theme", "dark")
    file_path = ws.write_temp_file("index.html", "<h1>RYNDAI</h1>")
    assert file_path.is_file()
    root_dir = ws.root
    ws.cleanup()
    assert not root_dir.exists()
    assert ws.notes == {}
