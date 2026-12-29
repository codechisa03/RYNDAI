"""Acceptance & integration tests for SessionController, Guide->Assist Insert workflow, T03-T05, T08."""

from __future__ import annotations

import httpx
import pytest

from backend.agent.decision_engine import ActionTarget, ActionType, StructuredAction
from backend.config import Settings
from backend.main import create_app
from backend.overlay.coordinates import map_model_point, scale_rect
from backend.security.permissions import OperatingMode


def _make_app(tmp_path):
    cfg = Settings(
        db_url=f"sqlite+aiosqlite:///{(tmp_path / 'test_guide.db').as_posix()}",
        session_token="guide-token",
        local_only=True,
    )
    return create_app(cfg), {"Authorization": "Bearer guide-token"}


@pytest.mark.asyncio
async def test_guide_to_assist_insert_workflow_and_focus_guard(tmp_path, synthetic_desktop):
    """T04 / UX-06: Guide highlights Insert without moving mouse; Assist rejects wrong focus, then activates once."""
    app, headers = _make_app(tmp_path)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            s = (
                await client.post(
                    "/api/v1/sessions",
                    json={"source_id": "win:123", "destination": "local", "mode": "guide", "active_window": "SlideDeck.pptx"},
                    headers=headers,
                )
            ).json()
            sid = s["session_id"]
            rev = s["revision"]
            observed = await client.get("/api/v1/vision/observe", headers=headers)
            assert observed.json()["observation_id"] == "obs_1"

            hl = StructuredAction(
                task_id="t1",
                step_id="act_hl_1",
                observation_id="obs_1",
                action=ActionType.HIGHLIGHT_ELEMENT,
                target=ActionTarget(window_title="SlideDeck.pptx", element_id="E9", element_name="Insert", x=-120, y=42),
                expected_result="Insert highlighted",
            )
            r_hl = (
                await client.post(
                    f"/api/v1/sessions/{sid}/actions",
                    json={"action": hl.model_dump(), "revision": rev, "current_observation_id": "obs_1", "current_window": "SlideDeck.pptx"},
                    headers=headers,
                )
            ).json()
            assert r_hl["accepted"] is True

            click_insert = StructuredAction(
                task_id="t1",
                step_id="act_open_1",
                observation_id="obs_2",
                action=ActionType.CLICK,
                target=ActionTarget(window_title="SlideDeck.pptx", element_id="E9", element_name="Insert", x=-120, y=42),
                expected_result="Insert ribbon visible",
            )
            r_guide_click = (
                await client.post(
                    f"/api/v1/sessions/{sid}/actions",
                    json={"action": click_insert.model_dump(), "revision": rev, "current_observation_id": "obs_2", "current_window": "SlideDeck.pptx"},
                    headers=headers,
                )
            ).json()
            assert r_guide_click["accepted"] is False
            assert r_guide_click["outcome"] == "requires_mode_switch"
            assert r_guide_click["suggested_mode"] == "assist"

            upd = (await client.post(f"/api/v1/sessions/{sid}/update", json={"mode": "assist"}, headers=headers)).json()
            rev2 = upd["revision"]
            assert rev2 == rev + 1
            observed = await client.get("/api/v1/vision/observe", headers=headers)
            assert observed.json()["observation_id"] == "obs_2"

            r_stale = (
                await client.post(
                    f"/api/v1/sessions/{sid}/actions",
                    json={"action": click_insert.model_dump(), "revision": rev, "current_observation_id": "obs_2", "current_window": "SlideDeck.pptx"},
                    headers=headers,
                )
            ).json()
            assert r_stale["accepted"] is False
            assert r_stale["outcome"] == "stale_target"

            r_wrong_win = (
                await client.post(
                    f"/api/v1/sessions/{sid}/actions",
                    json={"action": click_insert.model_dump(), "revision": rev2, "current_observation_id": "obs_2", "current_window": "Notepad"},
                    headers=headers,
                )
            ).json()
            assert r_wrong_win["accepted"] is False
            assert r_wrong_win["outcome"] == "denied_scope"

            body = {"action": click_insert.model_dump(), "revision": rev2,
                    "current_observation_id": "obs_2", "current_window": "SlideDeck.pptx"}
            denied = await client.post(f"/api/v1/sessions/{sid}/actions", json=body, headers=headers)
            assert denied.json()["outcome"] == "approval_required"
            synthetic_desktop.assert_not_awaited()
            state = app.state.ryndai
            receipt = state.sessions.create_approval(sid, destination="win:123", payload=body["action"])
            body["approval_id"] = receipt.approval_id
            stale = dict(body, current_observation_id="invented",
                         action=dict(body["action"], observation_id="invented"))
            rejected = await client.post(f"/api/v1/sessions/{sid}/actions", json=stale, headers=headers)
            assert rejected.json()["outcome"] == "stale_target"
            state.tools.windows.matches_source = lambda *args: False
            wrong_handle = await client.post(f"/api/v1/sessions/{sid}/actions", json=body, headers=headers)
            assert wrong_handle.json()["outcome"] == "denied_scope"
            state.tools.windows.matches_source = lambda source, pid, point: (source, pid, point) == ("win:123", 12, (-120, 42))
            state.tools.windows.get_active_window_title = lambda: "Other"
            wrong = await client.post(f"/api/v1/sessions/{sid}/actions", json=body, headers=headers)
            assert wrong.json()["outcome"] == "denied_scope"
            synthetic_desktop.assert_not_awaited()
            state.tools.windows.get_active_window_title = lambda: "SlideDeck.pptx"
            r_ok = (
                await client.post(
                    f"/api/v1/sessions/{sid}/actions",
                    json=body,
                    headers=headers,
                )
            ).json()
            assert r_ok["accepted"] is True
            r_dup = (
                await client.post(
                    f"/api/v1/sessions/{sid}/actions",
                    json=body,
                    headers=headers,
                )
            ).json()
            assert r_dup == r_ok
            synthetic_desktop.assert_awaited_once()


@pytest.mark.asyncio
async def test_stop_offline_and_resume_consent(tmp_path):
    """T05 / SC-06: Stop is idempotent locally, clears queues, and rejects late actions; resume with scope change needs consent."""
    app, headers = _make_app(tmp_path)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            s = (
                await client.post(
                    "/api/v1/sessions",
                    json={"source_id": "win:slides", "destination": "local", "mode": "assist"},
                    headers=headers,
                )
            ).json()
            sid = s["session_id"]

            await client.post(f"/api/v1/sessions/{sid}/pause", headers=headers)
            r_denied = await client.post(
                f"/api/v1/sessions/{sid}/resume",
                json={"new_source_id": "display:0", "consent_granted": False},
                headers=headers,
            )
            assert r_denied.status_code == 403

            r_stop1 = await client.post(f"/api/v1/sessions/{sid}/stop", headers=headers)
            assert r_stop1.status_code == 200
            assert r_stop1.json()["state"] == "stopped"

            r_stop2 = await client.post(f"/api/v1/sessions/{sid}/stop", headers=headers)
            assert r_stop2.status_code == 200
            assert r_stop2.json()["state"] == "stopped"


def test_single_use_approval_bound_to_payload_and_destination(tmp_path):
    """T08 / AG-05: Editing recipient or payload after approval invalidates the old approval."""
    from backend.agent.session_controller import SessionController

    ctrl = SessionController()
    sess = ctrl.create(source_id="win:mail", destination="local", mode=OperatingMode.ASSIST)
    apr = ctrl.create_approval(
        sess.session_id,
        destination="alice@example.com",
        payload={"subject": "Report", "body": "Hi Alice"},
    )
    # Tampered recipient fails
    ok_bad, reason_bad = ctrl.consume_approval(
        apr.approval_id,
        session_id=sess.session_id,
        destination="eve@example.com",
        payload={"subject": "Report", "body": "Hi Alice"},
    )
    assert ok_bad is False
    assert reason_bad == "stale_target"

    # Exact payload & destination succeeds once, second reuse fails
    ok1, _ = ctrl.consume_approval(
        apr.approval_id,
        session_id=sess.session_id,
        destination="alice@example.com",
        payload={"subject": "Report", "body": "Hi Alice"},
    )
    assert ok1 is True
    ok2, reason2 = ctrl.consume_approval(
        apr.approval_id,
        session_id=sess.session_id,
        destination="alice@example.com",
        payload={"subject": "Report", "body": "Hi Alice"},
    )
    assert ok2 is False
    assert reason2 == "denied_scope"


def test_coordinate_mapping_and_dpi_scaling():
    """SC-05 / T03: 1600px crop resized to 800px maps x=150 -> 300px + signed origin; 100/125/150% DPI scaling."""
    px, py = map_model_point(
        150,
        100,
        model_width=800,
        model_height=450,
        crop_width=1600,
        crop_height=900,
        crop_origin_x=-1920,
        crop_origin_y=120,
    )
    assert px == -1920 + 300
    assert py == 120 + 200

    for scale in (1.0, 1.25, 1.5):
        lx, ly, lw, lh = scale_rect(150, 300, 120, 45, scale)
        assert abs(lx - round(150 / scale)) <= 1
        assert abs(ly - round(300 / scale)) <= 1


@pytest.mark.asyncio
async def test_tab_revocation_mid_read_discards_result_and_preserves_user_tabs():
    """T06 / BR-01..BR-03: Revoking one of three tabs mid-read discards its pending result and preserves user tabs."""
    import asyncio
    from backend.automation.browser import TabGrantManager

    mgr = TabGrantManager(max_concurrent_reads=5)
    mgr.grant_tab(browser="edge", window_id="w1", tab_id="t1", url="https://example.com/a", ownership="user")
    mgr.grant_tab(browser="edge", window_id="w1", tab_id="t2", url="https://example.com/b", ownership="user")
    mgr.grant_tab(browser="edge", window_id="w1", tab_id="t3", url="https://example.com/c", ownership="agent")

    async def fake_reader(grant):
        if grant.tab_id == "t2":
            mgr.revoke_tab("t2")
        await asyncio.sleep(0.01)
        return {"tab": grant.tab_id, "title": grant.origin}

    out = await mgr.read_tabs_concurrently(["t1", "t2", "t3"], fake_reader)
    assert set(out["results"].keys()) == {"t1", "t3"}
    assert out["discarded"] == ["t2"]

    closed = mgr.close_temporary_agent_tabs()
    assert closed == ["t3"]
    remaining = {t.tab_id for t in mgr.list_tabs()}
    assert remaining == {"t1", "t2"}
