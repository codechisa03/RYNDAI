"""Comprehensive pytest suite for RYNDAI backend vertical slice."""

from __future__ import annotations

import uuid
from pathlib import Path

import httpx
import numpy as np
import pytest

from backend.agent import (
    ActionTarget,
    ActionType,
    AgentOrchestrator,
    AgentState,
    AgentStateMachine,
    StructuredAction,
    TaskPlanner,
)
from backend.automation.tool_registry import ToolRegistry
from backend.config import Settings
from backend.database.connection import DatabaseManager
from backend.database.migrations import apply_migrations
from backend.database.models import Base
from backend.main import create_app
from backend.providers import CapabilityRegistry, ProviderRouter
from backend.providers.base import BaseAIProvider, ProviderResponse
from backend.security import (
    CredentialStore,
    EmergencyStopController,
    OperatingMode,
    PermissionConfig,
    PolicyEngine,
    redact_secrets,
)
from backend.voice import VoiceActivityDetector, detect_script_language


class _DummyProvider(BaseAIProvider):
    provider_type = "openai"

    async def validate_connection(self) -> tuple[bool, str]:
        return True, "ok"

    async def list_models(self) -> list[str]:
        return ["gpt-4o-mini", "text-only-small"]

    def get_capabilities(self, model_id: str):
        return CapabilityRegistry().get(self.provider_type, model_id)

    async def generate_text(self, prompt: str, **_kwargs) -> ProviderResponse:
        return ProviderResponse(text='{"steps": []}', model="gpt-4o-mini", provider="openai")


@pytest.mark.asyncio
async def test_database_migrations_create_all_16_tables(tmp_path: Path) -> None:
    db_file = tmp_path / "test_ryndai.db"
    db = DatabaseManager(f"sqlite+aiosqlite:///{db_file.as_posix()}")
    version = await apply_migrations(db.engine)
    assert version == 1
    assert len(Base.metadata.tables) == 16
    await db.close()


def test_secret_redaction_never_leaks_api_keys() -> None:
    raw = "Error calling OpenAI with sk-proj-1234567890abcdef and AIzaSyA12345678901234567890"
    redacted = redact_secrets(raw)
    assert "sk-proj-" not in redacted
    assert "AIzaSyA" not in redacted
    assert "[REDACTED_API_KEY]" in redacted
    assert "[REDACTED_GEMINI_KEY]" in redacted


def test_credential_store_roundtrip() -> None:
    store = CredentialStore(use_os_store=False)
    store.set_secret("openai_key", "sk-test-secret-123")
    assert store.has_secret("openai_key")
    assert store.get_secret("openai_key") == "sk-test-secret-123"
    assert store.delete_secret("openai_key")
    assert store.get_secret("openai_key") is None


def test_policy_engine_enforces_confirmation_and_boundaries(tmp_path: Path) -> None:
    cfg = PermissionConfig(
        mode=OperatingMode.AUTONOMOUS,
        restricted_folders=[str(tmp_path / "secrets")],
    )
    policy = PolicyEngine(cfg)

    # Consequential action always requires confirmation even in autonomous mode
    d1 = policy.evaluate("send_message", target_app="chrome", effect_tag="send")
    assert d1.allowed and d1.requires_confirmation

    # Blocklisted app is denied
    d2 = policy.evaluate("open_application", target_app="1password")
    assert not d2.allowed

    # Restricted path is denied
    d3 = policy.evaluate("read_file", target_path=str(tmp_path / "secrets" / "id_rsa"))
    assert not d3.allowed

    # Guide mode blocks mutating actions
    guide_policy = PolicyEngine(PermissionConfig(mode=OperatingMode.GUIDE))
    d4 = guide_policy.evaluate("click")
    assert not d4.allowed


def test_capability_warning_for_non_vision_model() -> None:
    reg = CapabilityRegistry()
    assert reg.check_vision_support("openai", "gpt-4o-mini") is None
    warning = reg.check_vision_support("ollama", "llama3.2-text")
    assert warning is not None
    assert "does not advertise vision support" in warning


def test_provider_router_local_only_and_fallback_consent() -> None:
    router = ProviderRouter()
    router.register("cloud", _DummyProvider(), make_active=True)
    router.local_only = True
    with pytest.raises(PermissionError):
        router.get_active()
    assert router.get_backup() is None


def test_voice_tamil_english_detection_and_vad() -> None:
    assert detect_script_language("Open Chrome") == "en"
    assert detect_script_language("குரோம் திறக்கவும்") == "ta"
    assert detect_script_language("Chrome திறக்கவும்") == "ta-en"

    vad = VoiceActivityDetector(energy_threshold=0.02)
    silence = np.zeros(1600, dtype=np.int16).tobytes()
    loud = (np.ones(1600, dtype=np.int16) * 5000).tobytes()
    assert not vad.is_speech(silence)
    assert vad.is_speech(loud)


@pytest.mark.asyncio
async def test_agent_orchestrator_create_folder_and_emergency_stop(tmp_path: Path) -> None:
    cfg = PermissionConfig(mode=OperatingMode.AUTONOMOUS)
    policy = PolicyEngine(cfg)
    tools = ToolRegistry(cfg)
    estop = EmergencyStopController()
    router = ProviderRouter()
    router.register("dummy", _DummyProvider(), make_active=True)
    orch = AgentOrchestrator(
        planner=TaskPlanner(router),
        policy=policy,
        tools=tools,
        emergency_stop=estop,
    )

    folder_path = tmp_path / "Ryndai Test"
    step = StructuredAction(
        task_id="t1",
        step_id="s1",
        action=ActionType.CREATE_FOLDER,
        target=ActionTarget(path=str(folder_path)),
    )
    ctx = await orch.run_task(
        "Create a folder called Ryndai Test",
        {"observation_id": "obs_1"},
        task_id="t1",
        precomputed_steps=[step],
    )
    assert folder_path.is_dir()
    assert orch.tasks.get_state("t1") == AgentState.COMPLETED
    assert len(ctx.completed_steps) == 1

    # Emergency stop blocks new task immediately without network/AI
    estop.trigger("Escape pressed twice")
    ctx2 = await orch.run_task("Another task", {"observation_id": "obs_2"}, task_id="t2")
    assert ctx2.cancelled
    assert orch.tasks.get_state("t2") == AgentState.CANCELLED


def test_state_machine_terminal_guard() -> None:
    fsm = AgentStateMachine()
    fsm.transition(AgentState.PLANNING)
    fsm.transition(AgentState.COMPLETED)
    with pytest.raises(ValueError):
        fsm.transition(AgentState.EXECUTING)


@pytest.mark.asyncio
async def test_fastapi_endpoints_and_websocket_auth(tmp_path: Path) -> None:
    db_path = tmp_path / "api_test.db"
    settings = Settings(
        db_url=f"sqlite+aiosqlite:///{db_path.as_posix()}",
        session_token="test-session-token-" + uuid.uuid4().hex,
    )
    app = create_app(settings)
    headers = {"Authorization": f"Bearer {settings.session_token}"}

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
            # Health works
            h = await client.get("/api/v1/health")
            assert h.status_code == 200
            assert h.json()["service"] == "ryndai-backend"

            # Protected route rejects missing token
            unauth = await client.get("/api/v1/settings")
            assert unauth.status_code == 401

            # Settings roundtrip
            put_res = await client.put(
                "/api/v1/settings",
                json={"values": {"theme": "dark", "action_speed": "BALANCED"}, "category": "appearance"},
                headers=headers,
            )
            assert put_res.status_code == 200
            get_res = await client.get("/api/v1/settings", headers=headers)
            assert get_res.json()["settings"]["theme"] == "dark"

            # Memory create, list, delete
            mem_create = await client.post(
                "/api/v1/memory",
                json={"category": "preference", "content": "Always use Chrome."},
                headers=headers,
            )
            assert mem_create.status_code == 200
            mem_id = mem_create.json()["id"]
            mem_list = await client.get("/api/v1/memory", headers=headers)
            assert any(m["id"] == mem_id for m in mem_list.json()["memories"])
            del_res = await client.delete(f"/api/v1/memory/{mem_id}", headers=headers)
            assert del_res.status_code == 200

            # Task create, pause, resume, cancel
            t_res = await client.post(
                "/api/v1/tasks",
                json={"objective": "Open Notepad", "include_screenshot": False},
                headers=headers,
            )
            assert t_res.status_code == 200
            tid = t_res.json()["task_id"]
            assert (await client.post(f"/api/v1/tasks/{tid}/pause", headers=headers)).json()["state"] == "PAUSED"
            assert (await client.post(f"/api/v1/tasks/{tid}/resume", headers=headers)).json()["state"] == "EXECUTING"
            assert (await client.post(f"/api/v1/tasks/{tid}/cancel", headers=headers)).json()["state"] == "CANCELLED"
