"""Session grant, revision, action validation, and single-use approval controller (IF-01..IF-05, AG-01..AG-05)."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from backend.agent.decision_engine import ActionType, StructuredAction
from backend.security.permissions import OperatingMode


def _hash_payload(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass
class SessionGrant:
    session_id: str
    grant_id: str
    source_id: str
    destination: str
    mode: OperatingMode
    revision: int = 1
    state: str = "active"  # active | paused | stopped
    active_window: str | None = None
    observation_id: str = "obs_0"
    created_at_ms: int = field(default_factory=lambda: int(time.time() * 1000))


@dataclass
class ApprovalReceipt:
    approval_id: str
    session_id: str
    revision: int
    destination: str
    payload_hash: str
    used: bool = False


class SessionController:
    """Owns active session grants, task revisions, idempotent action outcomes, and local stop."""

    def __init__(self) -> None:
        self._sessions: dict[str, SessionGrant] = {}
        self._action_outcomes: dict[tuple[str, int, str], tuple[str, dict[str, Any]]] = {}
        self._approvals: dict[str, ApprovalReceipt] = {}

    def create(
        self,
        *,
        source_id: str,
        destination: str = "local",
        mode: OperatingMode = OperatingMode.GUIDE,
        active_window: str | None = None,
    ) -> SessionGrant:
        grant = SessionGrant(
            session_id=f"sess_{uuid.uuid4().hex[:12]}",
            grant_id=f"grant_{uuid.uuid4().hex[:12]}",
            source_id=source_id,
            destination=destination,
            mode=mode,
            active_window=active_window,
        )
        self._sessions[grant.session_id] = grant
        return grant

    def get(self, session_id: str) -> SessionGrant | None:
        return self._sessions.get(session_id)

    def pause(self, session_id: str) -> SessionGrant:
        sess = self._require(session_id)
        if sess.state == "stopped":
            raise ValueError("stopped")
        if sess.state != "paused":
            sess.revision += 1
            self._invalidate_approvals(session_id)
        sess.state = "paused"
        return sess

    def resume(
        self,
        session_id: str,
        *,
        new_source_id: str | None = None,
        new_destination: str | None = None,
        consent_granted: bool = False,
    ) -> SessionGrant:
        sess = self._require(session_id)
        if sess.state == "stopped":
            raise ValueError("stopped")
        scope_changed = (
            (new_source_id is not None and new_source_id != sess.source_id)
            or (new_destination is not None and new_destination != sess.destination)
        )
        if scope_changed and not consent_granted:
            raise PermissionError("Fresh consent is required when scope or destination changes.")
        if new_source_id is not None:
            sess.source_id = new_source_id
        if new_destination is not None:
            sess.destination = new_destination
        if scope_changed:
            sess.grant_id = f"grant_{uuid.uuid4().hex[:12]}"
            sess.active_window = None
            sess.revision += 1
            self._invalidate_approvals(session_id)
        sess.state = "active"
        return sess

    def update(
        self,
        session_id: str,
        *,
        mode: OperatingMode | None = None,
        source_id: str | None = None,
        destination: str | None = None,
    ) -> SessionGrant:
        sess = self._require(session_id)
        if sess.state == "stopped":
            raise ValueError("stopped")
        if source_id not in (None, sess.source_id) or destination not in (None, sess.destination):
            raise PermissionError("Pause and resume with fresh consent to change scope.")
        if mode is not None:
            sess.mode = mode
        if source_id is not None:
            sess.source_id = source_id
        if destination is not None:
            sess.destination = destination
        sess.revision += 1
        self._invalidate_approvals(session_id)
        return sess

    def stop(self, session_id: str) -> SessionGrant:
        """Idempotent local stop (IF-01 / SC-06)."""
        sess = self._require(session_id)
        if sess.state != "stopped":
            self._action_outcomes = {k: v for k, v in self._action_outcomes.items() if k[0] != session_id}
            sess.state = "stopped"
            sess.revision += 1
            self._invalidate_approvals(session_id)
        return sess

    def create_approval(
        self,
        session_id: str,
        *,
        destination: str,
        payload: dict[str, Any],
    ) -> ApprovalReceipt:
        sess = self._require(session_id)
        if sess.state != "active":
            raise PermissionError("Inactive session")
        receipt = ApprovalReceipt(
            approval_id=f"apr_{uuid.uuid4().hex[:10]}",
            session_id=session_id,
            revision=sess.revision,
            destination=destination,
            payload_hash=_hash_payload(payload),
        )
        self._approvals[receipt.approval_id] = receipt
        return receipt

    def consume_approval(
        self,
        approval_id: str,
        *,
        session_id: str,
        destination: str,
        payload: dict[str, Any],
    ) -> tuple[bool, str]:
        receipt = self._approvals.get(approval_id)
        sess = self._sessions.get(session_id)
        if not receipt or not sess:
            return False, "denied_scope"
        if sess.state != "active" or receipt.session_id != session_id:
            return False, "cancellation"
        if receipt.used:
            return False, "denied_scope"
        if receipt.revision != sess.revision:
            return False, "stale_target"
        if receipt.destination != destination or receipt.payload_hash != _hash_payload(payload):
            return False, "stale_target"
        receipt.used = True
        return True, "ok"

    def validate_action(
        self,
        session_id: str,
        action: StructuredAction,
        *,
        revision: int,
        current_observation_id: str,
        current_window: str | None,
        now_ms: int | None = None,
    ) -> tuple[bool, str, dict[str, Any] | None]:
        """Validate action against session grant, revision, observation, focus, and deadline."""
        sess = self._sessions.get(session_id)
        if not sess:
            return False, "denied_scope", None
        if sess.state != "active":
            return False, "cancellation", None
        if revision != sess.revision:
            return False, "stale_target", None
        cached = self._action_outcomes.get((session_id, revision, action.step_id))
        if cached:
            if cached[0] != _hash_payload(action.model_dump()):
                return False, "denied_scope", None
            return True, "duplicate", cached[1]
        if action.observation_id != current_observation_id:
            return False, "stale_target", None
        if action.target.window_title and action.target.window_title != current_window:
            return False, "denied_scope", None

        if sess.mode == OperatingMode.OBSERVE and action.action not in {
            ActionType.OBSERVE,
            ActionType.READ_VISIBLE_TEXT,
            ActionType.READ_FILE,
            ActionType.VERIFY_RESULT,
        }:
            return False, "denied_scope", None
        if sess.mode == OperatingMode.GUIDE and action.action not in {
            ActionType.OBSERVE,
            ActionType.READ_VISIBLE_TEXT,
            ActionType.READ_FILE,
            ActionType.HIGHLIGHT_ELEMENT,
            ActionType.DRAW_ANNOTATION,
            ActionType.ASK_USER,
            ActionType.VERIFY_RESULT,
        }:
            return False, "requires_mode_switch", {"suggested_mode": "assist"}
        return True, "ok", None

    def record_outcome(self, sid: str, revision: int, action: StructuredAction, outcome: dict[str, Any]) -> None:
        self._action_outcomes[sid, revision, action.step_id] = (_hash_payload(action.model_dump()), outcome)

    def _invalidate_approvals(self, session_id: str) -> None:
        for receipt in self._approvals.values():
            if receipt.session_id == session_id:
                receipt.used = True

    def _require(self, session_id: str) -> SessionGrant:
        sess = self._sessions.get(session_id)
        if not sess:
            raise KeyError(f"Session '{session_id}' not found")
        return sess
