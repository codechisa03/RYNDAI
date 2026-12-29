"""Versioned REST API routes (/api/v1/*) for RYNDAI."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from backend.automation.dispatch import dispatch_guard
from backend.agent.decision_engine import ActionType, StructuredAction
from backend.overlay.annotations import AnnotationItem, AnnotationKind
from backend.agent.state_machine import AgentState
from backend.api.deps import AppState, get_app_state, verify_session_token
from backend.security.permissions import OperatingMode
from backend.vision.recorder import ObservationProfile
from backend.overlay.multi_cursor import plan_multi_cursor_drawing
from backend.database.models import ActionLog, Memory, ProviderProfile, Setting, Task
from backend.memory.embeddings import compute_local_embedding
from backend.providers import (
    CustomOpenAIProvider,
    GeminiProvider,
    OllamaProvider,
    OpenAIProvider,
    OpenRouterProvider,
)

router = APIRouter(prefix="/api/v1")


class SettingsUpdate(BaseModel):
    values: dict[str, Any]
    category: str = "general"


class ProviderTestRequest(BaseModel):
    provider_type: str
    api_key: str = ""
    base_url: str | None = None
    default_model: str | None = None
    save_profile: bool = False
    profile_id: str | None = None
    display_name: str | None = None


class TaskCreateRequest(BaseModel):
    objective: str = Field(min_length=1, max_length=4000)
    include_screenshot: bool = False


class TaskUpdateRequest(BaseModel):
    instruction: str = Field(min_length=1, max_length=4000)


class MemoryCreateRequest(BaseModel):
    category: str = "preference"
    content: str = Field(min_length=1, max_length=4000)
    metadata: dict[str, Any] | None = None


class SessionCreateRequest(BaseModel):
    source_id: str = Field(min_length=1, max_length=256)
    destination: str = "local"
    mode: OperatingMode = OperatingMode.GUIDE
    active_window: str | None = None


class SessionUpdateRequest(BaseModel):
    mode: OperatingMode | None = None
    source_id: str | None = None
    destination: str | None = None


class SessionResumeRequest(BaseModel):
    new_source_id: str | None = None
    new_destination: str | None = None
    consent_granted: bool = Field(default=False, strict=True)


class SessionActionRequest(BaseModel):
    action: StructuredAction
    revision: int
    current_observation_id: str
    current_window: str | None = None
    deadline_ms: int | None = None
    approval_id: str | None = None


@router.post("/emergency-stop", dependencies=[Depends(verify_session_token)])
async def emergency_stop(state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    state.emergency_stop.trigger("local_stop")
    state.analyzer.clear()
    await state.recorder.stop()
    state.recorder.clear_buffer()
    await state.task_queue.clear()
    state.annotations.clear()
    state.tools.release_all_inputs()
    return {"stopped": True}


@router.get("/health")
async def health(state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "ryndai-backend",
        "version": "0.1.0",
        "emergency_stopped": state.emergency_stop.is_stopped,
        "local_only": state.permissions.local_only,
    }


@router.get("/settings", dependencies=[Depends(verify_session_token)])
async def get_settings(state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    async with state.db.session() as sess:
        rows = (await sess.execute(select(Setting))).scalars().all()
        return {"settings": {r.key: r.value_json for r in rows}}


@router.put("/settings", dependencies=[Depends(verify_session_token)])
async def update_settings(
    payload: SettingsUpdate,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    async with state.db.session() as sess:
        for k, v in payload.values.items():
            existing = await sess.get(Setting, k)
            if existing:
                existing.value_json = v
                existing.category = payload.category
            else:
                sess.add(Setting(key=k, value_json=v, category=payload.category))
    if "local_only" in payload.values:
        val = bool(payload.values["local_only"])
        state.permissions.local_only = val
        state.router.local_only = val
    if "screen_sharing_enabled" in payload.values:
        val = bool(payload.values["screen_sharing_enabled"])
        state.permissions.screen_sharing_enabled = val
        if not val and state.recorder.is_recording:
            await state.recorder.stop()
    return {"updated": list(payload.values.keys())}


@router.get("/providers", dependencies=[Depends(verify_session_token)])
async def list_providers(state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    async with state.db.session() as sess:
        rows = (await sess.execute(select(ProviderProfile))).scalars().all()
        return {
            "providers": [
                {
                    "id": r.id,
                    "provider_type": r.provider_type,
                    "display_name": r.display_name,
                    "base_url": r.base_url,
                    "has_credential": bool(r.credential_ref and state.credentials.has_secret(r.credential_ref)),
                    "default_model": r.default_model,
                    "vision_model": r.vision_model,
                    "voice_model": r.voice_model,
                    "enabled": r.enabled,
                }
                for r in rows
            ]
        }


def _build_provider(req: ProviderTestRequest):
    ptype = req.provider_type.lower()
    if ptype == "openai":
        return OpenAIProvider(api_key=req.api_key, default_model=req.default_model or "gpt-4o-mini")
    if ptype == "gemini":
        return GeminiProvider(api_key=req.api_key, default_model=req.default_model or "gemini-2.5-flash")
    if ptype == "openrouter":
        return OpenRouterProvider(api_key=req.api_key, default_model=req.default_model or "openai/gpt-4o-mini")
    if ptype == "ollama":
        return OllamaProvider(base_url=req.base_url or "http://127.0.0.1:11434", default_model=req.default_model or "qwen2.5-vl:7b")
    if ptype == "custom":
        if not req.base_url:
            raise HTTPException(status_code=400, detail="base_url is required for custom provider")
        return CustomOpenAIProvider(
            api_key=req.api_key,
            base_url=req.base_url,
            default_model=req.default_model or "default",
        )
    raise HTTPException(status_code=400, detail=f"Unsupported provider_type: {req.provider_type}")


@router.post("/providers/test", dependencies=[Depends(verify_session_token)])
async def test_provider(
    req: ProviderTestRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    provider = _build_provider(req)
    ok, message = await provider.validate_connection()
    if req.save_profile:
        pid = req.profile_id or f"prov_{uuid.uuid4().hex[:8]}"
        cred_ref = f"provider_{pid}" if req.api_key else None
        if cred_ref and req.api_key:
            state.credentials.set_secret(cred_ref, req.api_key)
        state.router.register(pid, provider, make_active=True)
        async with state.db.session() as sess:
            sess.add(
                ProviderProfile(
                    id=pid,
                    provider_type=req.provider_type.lower(),
                    display_name=req.display_name or req.provider_type.title(),
                    base_url=req.base_url,
                    credential_ref=cred_ref,
                    default_model=req.default_model,
                )
            )
    return {"ok": ok, "message": message}


@router.get("/models", dependencies=[Depends(verify_session_token)])
async def list_models(state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    try:
        active = state.router.get_active()
        models = await active.list_models()
        return {"provider": active.provider_type, "models": models}
    except Exception as exc:
        return {"provider": None, "models": [], "warning": str(exc)}


@router.post("/tasks", dependencies=[Depends(verify_session_token)])
async def create_task(
    req: TaskCreateRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    if req.include_screenshot:
        frame = await vision_observe(state=state)
        obs = {"observation_id": f"frame_{frame['frame_id']}"}
    else:
        obs = {"observation_id": f"task_{uuid.uuid4().hex}"}
    ctx = state.orchestrator.tasks.create(req.objective)
    async with state.db.session() as sess:
        sess.add(
            Task(
                id=ctx.task_id,
                objective=req.objective,
                state=AgentState.IDLE.value,
                mode=state.permissions.mode.value,
            )
        )
    return {"task_id": ctx.task_id, "objective": ctx.objective, "observation_id": obs["observation_id"]}


@router.get("/tasks/{task_id}", dependencies=[Depends(verify_session_token)])
async def get_task(task_id: str, state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    ctx = state.orchestrator.tasks.get(task_id)
    if ctx:
        return {
            "task_id": ctx.task_id,
            "objective": ctx.objective,
            "state": state.orchestrator.tasks.get_state(task_id).value,
            "completed_steps": len(ctx.completed_steps),
            "pending_steps": len(ctx.pending_steps),
            "paused": ctx.paused,
            "cancelled": ctx.cancelled,
        }
    async with state.db.session() as sess:
        row = await sess.get(Task, task_id)
        if not row:
            raise HTTPException(status_code=404, detail="Task not found")
        return {"task_id": row.id, "objective": row.objective, "state": row.state}


@router.post("/tasks/{task_id}/pause", dependencies=[Depends(verify_session_token)])
async def pause_task(task_id: str, state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    ctx = state.orchestrator.tasks.get(task_id)
    if not ctx:
        raise HTTPException(status_code=404, detail="Task not found")
    ctx.paused = True
    state.orchestrator.tasks.set_state(task_id, AgentState.PAUSED)
    return {"task_id": task_id, "state": "PAUSED"}


@router.post("/tasks/{task_id}/resume", dependencies=[Depends(verify_session_token)])
async def resume_task(task_id: str, state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    ctx = state.orchestrator.tasks.get(task_id)
    if not ctx:
        raise HTTPException(status_code=404, detail="Task not found")
    ctx.paused = False
    state.orchestrator.tasks.set_state(task_id, AgentState.EXECUTING)
    return {"task_id": task_id, "state": "EXECUTING"}


@router.post("/tasks/{task_id}/cancel", dependencies=[Depends(verify_session_token)])
async def cancel_task(task_id: str, state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    ctx = state.orchestrator.tasks.get(task_id)
    if not ctx:
        raise HTTPException(status_code=404, detail="Task not found")
    ctx.cancelled = True
    state.tools.release_all_inputs()
    state.orchestrator.tasks.set_state(task_id, AgentState.CANCELLED)
    return {"task_id": task_id, "state": "CANCELLED"}


@router.post("/tasks/{task_id}/update", dependencies=[Depends(verify_session_token)])
async def update_task(
    task_id: str,
    req: TaskUpdateRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    ctx = state.orchestrator.tasks.get(task_id)
    if not ctx:
        raise HTTPException(status_code=404, detail="Task not found")
    state.orchestrator.interruption.apply_correction(ctx, req.instruction, [])
    return {"task_id": task_id, "objective": ctx.objective}


@router.post("/approvals/{approval_id}/approve", dependencies=[Depends(verify_session_token)])
async def approve_action(
    approval_id: str,
    task_id: str,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    try:
        ctx = await state.orchestrator.approve_step(task_id, approval_id)
        return {"approved": True, "task_id": ctx.task_id, "completed_steps": len(ctx.completed_steps)}
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.post("/approvals/{approval_id}/reject", dependencies=[Depends(verify_session_token)])
async def reject_action(
    approval_id: str,
    task_id: str,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    ctx = state.orchestrator.tasks.get(task_id)
    if not ctx:
        raise HTTPException(status_code=404, detail="Task not found")
    ctx.cancelled = True
    state.orchestrator.tasks.set_state(task_id, AgentState.CANCELLED)
    return {"rejected": True, "approval_id": approval_id, "state": "CANCELLED"}


@router.get("/history", dependencies=[Depends(verify_session_token)])
async def get_history(state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    async with state.db.session() as sess:
        rows = (await sess.execute(select(ActionLog))).scalars().all()
        return {
            "history": [
                {
                    "id": r.id,
                    "task_id": r.task_id,
                    "action": r.action,
                    "summary": r.redacted_summary,
                    "outcome": r.outcome,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ]
        }


@router.delete("/history", dependencies=[Depends(verify_session_token)])
async def clear_history(state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    async with state.db.session() as sess:
        await sess.execute(delete(ActionLog))
    return {"cleared": True}


@router.get("/memory", dependencies=[Depends(verify_session_token)])
async def list_memories(state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    async with state.db.session() as sess:
        rows = (await sess.execute(select(Memory))).scalars().all()
        return {
            "memories": [
                {"id": r.id, "category": r.category, "content": r.content, "approved": r.approved}
                for r in rows
            ]
        }


@router.post("/memory", dependencies=[Depends(verify_session_token)])
async def create_memory(
    req: MemoryCreateRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    mid = f"mem_{uuid.uuid4().hex[:10]}"
    emb = compute_local_embedding(req.content)
    async with state.db.session() as sess:
        sess.add(
            Memory(
                id=mid,
                category=req.category,
                content=req.content,
                metadata_json=req.metadata,
                embedding_json=emb,
                approved=True,
            )
        )
    return {"id": mid, "category": req.category, "content": req.content}


@router.delete("/memory/{memory_id}", dependencies=[Depends(verify_session_token)])
async def delete_memory(memory_id: str, state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    async with state.db.session() as sess:
        row = await sess.get(Memory, memory_id)
        if not row:
            raise HTTPException(status_code=404, detail="Memory not found")
        await sess.delete(row)
    return {"deleted": memory_id}


def _check_capture(state):
    grant = state.sessions.get(state.capture_session)
    if state.emergency_stop.is_stopped or not grant or grant.state != "active":
        raise HTTPException(409, "Capture inactive")


@router.get("/vision/observe", dependencies=[Depends(verify_session_token)])
async def vision_observe(
    use_ai: bool = False,
    prompt: str = "Summarize the active screen.",
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    _check_capture(state)
    if use_ai:
        raise HTTPException(403, "Remote capture requires verified filtering and destination")
    try:
        ctx = await state.analyzer.analyze_current(use_ai=use_ai, prompt=prompt)
    except (PermissionError, OSError, TypeError, AttributeError):
        raise HTTPException(409, "Shared source unavailable")
    return {**ctx.model_dump(), "observation_id": f"obs_{ctx.frame_id}"}


@router.post("/vision/record/start", dependencies=[Depends(verify_session_token)])
async def vision_record_start(
    profile: ObservationProfile = ObservationProfile.BALANCED,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    _check_capture(state)
    state.recorder.profile = profile
    state.recorder.start()
    return state.recorder.metrics()


@router.post("/vision/record/stop", dependencies=[Depends(verify_session_token)])
async def vision_record_stop(state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    state.analyzer.clear()
    await state.recorder.stop()
    return state.recorder.metrics()


@router.get("/vision/benchmark", dependencies=[Depends(verify_session_token)])
async def vision_benchmark(state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    return state.recorder.metrics()


@router.post("/tasks/queue", dependencies=[Depends(verify_session_token)])
async def enqueue_task(
    req: TaskCreateRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    _check_capture(state)
    if not state.task_queue._runner:
        async def _runner(qtask):
            _check_capture(state)
            if qtask.metadata.get("epoch") != state.recorder.epoch:
                raise PermissionError("Observation expired")
            ctx = await state.analyzer.analyze_current(use_ai=False)
            return {"objective": qtask.objective, "frame_id": ctx.frame_id, "window": ctx.window_title}
        state.task_queue.start(_runner)
    qtask = await state.task_queue.enqueue(req.objective, metadata={"epoch": state.recorder.epoch})
    return {"task_id": qtask.task_id, "objective": qtask.objective, "status": qtask.status}


@router.post("/overlay/draw", dependencies=[Depends(verify_session_token)])
async def overlay_draw(
    subject: str,
    center_x: int = 640,
    center_y: int = 400,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    drawing = plan_multi_cursor_drawing(subject, center_x=center_x, center_y=center_y)
    payload = {"type": "multi_cursor_draw", **drawing.model_dump()}
    for ws in list(state.ws_clients.get("annotations", set())):
        try:
            await ws.send_json(payload)
        except Exception:
            state.ws_clients["annotations"].discard(ws)
    return drawing.model_dump()


@router.post("/sessions", dependencies=[Depends(verify_session_token)])
async def create_session(
    req: SessionCreateRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    grant = state.sessions.create(
        source_id=req.source_id,
        destination=req.destination,
        mode=req.mode,
        active_window=req.active_window,
    )
    if state.capture_session:
        state.sessions.stop(state.capture_session)
        state.analyzer.clear()
        await state.recorder.stop()
    state.capture_session = grant.session_id
    state.emergency_stop.reset()
    state.annotations.clear()
    state.analyzer.clear()
    state.recorder.bind_source(session_id=grant.session_id, source_id=grant.source_id, revision=grant.revision)
    state.permissions.mode = grant.mode
    return {
        "session_id": grant.session_id,
        "grant_id": grant.grant_id,
        "source_id": grant.source_id,
        "destination": grant.destination,
        "mode": grant.mode.value,
        "revision": grant.revision,
        "state": grant.state,
    }


@router.get("/sessions/{session_id}/status", dependencies=[Depends(verify_session_token)])
async def get_session_status(session_id: str, state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    grant = state.sessions.get(session_id)
    if not grant:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "session_id": grant.session_id,
        "grant_id": grant.grant_id,
        "source_id": grant.source_id,
        "destination": grant.destination,
        "mode": grant.mode.value,
        "revision": grant.revision,
        "state": grant.state,
    }


@router.post("/sessions/{session_id}/pause", dependencies=[Depends(verify_session_token)])
async def pause_session(session_id: str, state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    try:
        grant = state.sessions.pause(session_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Session not found")
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    state.analyzer.clear()
    await state.recorder.stop()
    state.annotations.clear()
    await state.task_queue.clear()
    state.tools.release_all_inputs()
    return {"session_id": grant.session_id, "state": grant.state, "revision": grant.revision}


@router.post("/sessions/{session_id}/resume", dependencies=[Depends(verify_session_token)])
async def resume_session(
    session_id: str,
    req: SessionResumeRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    try:
        grant = state.sessions.resume(
            session_id,
            new_source_id=req.new_source_id,
            new_destination=req.new_destination,
            consent_granted=req.consent_granted,
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="Session not found")
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    state.recorder.bind_source(session_id=session_id, source_id=grant.source_id, revision=grant.revision)
    return {
        "session_id": grant.session_id,
        "state": grant.state,
        "revision": grant.revision,
        "source_id": grant.source_id,
        "destination": grant.destination,
    }


@router.post("/sessions/{session_id}/update", dependencies=[Depends(verify_session_token)])
async def update_session(
    session_id: str,
    req: SessionUpdateRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    try:
        grant = state.sessions.update(
            session_id,
            mode=req.mode,
            source_id=req.source_id,
            destination=req.destination,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except KeyError:
        raise HTTPException(status_code=404, detail="Session not found")
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    state.analyzer.clear()
    state.annotations.clear()
    if grant.state == "active":
        state.recorder.bind_source(session_id=session_id, source_id=grant.source_id, revision=grant.revision)
    state.permissions.mode = grant.mode
    await state.task_queue.clear()
    return {
        "session_id": grant.session_id,
        "mode": grant.mode.value,
        "revision": grant.revision,
        "state": grant.state,
    }


@router.post("/sessions/{session_id}/stop", dependencies=[Depends(verify_session_token)])
async def stop_session(session_id: str, state: AppState = Depends(get_app_state)) -> dict[str, Any]:
    try:
        grant = state.sessions.stop(session_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Session not found")
    state.emergency_stop.trigger("session_stop")
    state.analyzer.clear()
    await state.recorder.stop()
    state.recorder.clear_buffer()
    await state.task_queue.clear()
    state.annotations.clear()
    state.tools.release_all_inputs()
    return {"session_id": grant.session_id, "state": grant.state, "revision": grant.revision}


@router.post("/sessions/{session_id}/actions", dependencies=[Depends(verify_session_token)])
async def dispatch_session_action(
    session_id: str,
    req: SessionActionRequest,
    state: AppState = Depends(get_app_state),
) -> dict[str, Any]:
    async with state.dispatch_lock:
        return await _dispatch(session_id, req, state)


async def _dispatch(session_id, req, state):
    import time as _time

    if state.emergency_stop.is_stopped or state.capture_session != session_id:
        return {"accepted": False, "outcome": "cancellation"}
    if req.deadline_ms is not None and int(_time.time() * 1000) > req.deadline_ms:
        return {"accepted": False, "outcome": "provider_timeout", "reason": "Action deadline expired."}

    ok, code, payload = state.sessions.validate_action(
        session_id,
        req.action,
        revision=req.revision,
        current_observation_id=req.current_observation_id,
        current_window=req.current_window,
    )
    if code == "duplicate":
        return payload or {"accepted": True, "outcome": "duplicate"}
    if not ok:
        return {"accepted": False, "outcome": code, **(payload or {})}

    action = req.action
    target = action.target
    grant = state.sessions.get(session_id)
    decision = state.policy.evaluate(action.action.value, target.application, target.path, action.effect_tag)
    if not decision.allowed:
        return {"accepted": False, "outcome": "denied_scope"}
    observation = state.recorder.observation()
    if not observation or observation[0] != action.observation_id:
        return {"accepted": False, "outcome": "stale_target"}
    _, pid, bounds, captured = observation
    if _time.perf_counter() - captured >= action.timeout_ms / 1000:
        return {"accepted": False, "outcome": "stale_target"}
    point = None
    if target.x is not None or target.y is not None:
        if (target.x is None or target.y is None or not bounds
                or not (bounds[0] <= target.x < bounds[2] and bounds[1] <= target.y < bounds[3])):
            return {"accepted": False, "outcome": "denied_scope"}
        point = (target.x, target.y)
    if decision.requires_confirmation:
        if not req.approval_id:
            return {"accepted": False, "outcome": "approval_required"}
    if action.action == ActionType.HIGHLIGHT_ELEMENT:
        if target.x is None or target.y is None:
            return {"accepted": False, "outcome": "stale_target"}
        item = state.annotations.add(AnnotationItem(kind=AnnotationKind.HIGHLIGHT, x=target.x,
            y=target.y, label=target.element_name or "", window_title=target.window_title))
        return {"accepted": True, "outcome": "proposed", "annotation": item.model_dump()}
    if not state.tools.windows.matches_source(grant.source_id, pid, point):
        return {"accepted": False, "outcome": "denied_scope"}
    if not grant.active_window or grant.active_window != target.window_title or (
            state.tools.windows.get_active_window_title() != grant.active_window):
        return {"accepted": False, "outcome": "denied_scope"}
    if decision.requires_confirmation:
        allowed, reason = state.sessions.consume_approval(req.approval_id, session_id=session_id,
            destination=grant.source_id, payload=action.model_dump())
        if not allowed:
            return {"accepted": False, "outcome": reason}
    state.sessions.record_outcome(session_id, req.revision, action,
        {"accepted": False, "outcome": "ambiguous_outcome"})
    def still_current():
        return (grant.state == "active" and grant.revision == req.revision
                and not state.emergency_stop.is_stopped and state.capture_session == session_id
                and state.recorder.observation() == observation
                and _time.perf_counter() - captured < action.timeout_ms / 1000
                and state.tools.windows.matches_source(grant.source_id, pid, point)
                and (req.deadline_ms is None or _time.time() * 1000 < req.deadline_ms)
                and state.tools.windows.get_active_window_title() == grant.active_window)

    token = dispatch_guard.set(still_current)
    try:
        result = await state.tools.execute(action)
    except PermissionError:
        return {"accepted": False, "outcome": "cancellation"}
    finally:
        dispatch_guard.reset(token)
    if grant.state != "active" or grant.revision != req.revision or state.emergency_stop.is_stopped:
        return {"accepted": False, "outcome": "cancellation"}
    ok_exec = bool(result.get("ok", result.get("success", False))) if isinstance(result, dict) else bool(getattr(result, "success", False))
    res_data = result if isinstance(result, dict) else result.model_dump()
    response = {
        "accepted": True,
        "outcome": "executed" if ok_exec else "failed",
        "action_id": req.action.step_id,
        "result": res_data,
    }
    state.sessions.record_outcome(session_id, req.revision, action, response)
    return response
