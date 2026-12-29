"""Shared application state and per-session authentication dependencies."""

from __future__ import annotations

import asyncio
import hmac
from fastapi import Header, HTTPException, Request, status

from backend.agent.orchestrator import AgentOrchestrator
from backend.agent.planner import TaskPlanner
from backend.agent.session_controller import SessionController
from backend.agent.task_queue import TaskQueue
from backend.automation.tool_registry import ToolRegistry
from backend.config import Settings
from backend.database.connection import DatabaseManager
from backend.overlay.annotations import AnnotationManager
from backend.providers.router import ProviderRouter
from backend.security.credentials import CredentialStore
from backend.security.emergency_stop import EmergencyStopController
from backend.security.permissions import PermissionConfig
from backend.security.policy_engine import PolicyEngine
from backend.vision.analyzer import ScreenAnalyzer
from backend.vision.perception import PerceptionEngine
from backend.vision.recorder import ScreenRecorder
from backend.voice.streaming import VoiceStreamManager


class AppState:
    """Holds initialized backend subsystems for the FastAPI app."""

    def __init__(self, settings: Settings, db: DatabaseManager) -> None:
        self.settings = settings
        self.db = db
        self.credentials = CredentialStore(use_os_store=None)
        self.permissions = PermissionConfig(local_only=settings.local_only)
        self.policy = PolicyEngine(self.permissions)
        self.emergency_stop = EmergencyStopController()
        self.router = ProviderRouter()
        self.router.local_only = settings.local_only
        self.tools = ToolRegistry(self.permissions)
        self.emergency_stop.register_callback(lambda _r: self.tools.release_all_inputs())
        self.perception = PerceptionEngine()
        self.recorder = ScreenRecorder()
        self.analyzer = ScreenAnalyzer(
            recorder=self.recorder,
            windows=self.tools.windows,
            mouse=self.tools.mouse,
            router=self.router,
        )
        self.task_queue = TaskQueue(self.emergency_stop)
        self.voice = VoiceStreamManager()
        self.annotations = AnnotationManager()
        self.dispatch_lock = asyncio.Lock()
        self.capture_session = None
        self.sessions = SessionController()
        self.planner = TaskPlanner(self.router)
        self.ws_clients: dict[str, set] = {
            "events": set(),
            "agent": set(),
            "voice": set(),
            "annotations": set(),
        }

        async def _broadcast(event: dict) -> None:
            for ws in list(self.ws_clients.get("events", set())):
                try:
                    await ws.send_json(event)
                except Exception:
                    self.ws_clients["events"].discard(ws)

        self.orchestrator = AgentOrchestrator(
            planner=self.planner,
            policy=self.policy,
            tools=self.tools,
            emergency_stop=self.emergency_stop,
            emit_event=_broadcast,
        )


def get_app_state(request: Request) -> AppState:
    return request.app.state.ryndai


def verify_session_token(
    request: Request,
    authorization: str | None = Header(default=None),
) -> None:
    expected = request.app.state.ryndai.settings.session_token
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    provided = authorization[7:].strip()
    if not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session token")
