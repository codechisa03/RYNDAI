"""Action outcome verification."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel

from .decision_engine import ActionType, StructuredAction


class VerificationResult(BaseModel):
    verified: bool
    reason: str


class ActionVerifier:
    """Verifies whether an executed action achieved its expected outcome."""

    async def verify(
        self,
        action: StructuredAction,
        execution_result: dict[str, Any],
        post_observation: dict[str, Any] | None = None,
    ) -> VerificationResult:
        if not execution_result.get("ok", False):
            return VerificationResult(
                verified=False,
                reason=str(execution_result.get("error", "Execution reported failure.")),
            )

        if action.action in {ActionType.CREATE_FILE, ActionType.SAVE_FILE} and action.target.path:
            exists = Path(action.target.path).is_file()
            return VerificationResult(
                verified=exists,
                reason="File verified on disk." if exists else "Expected file does not exist.",
            )

        if action.action == ActionType.CREATE_FOLDER and action.target.path:
            exists = Path(action.target.path).is_dir()
            return VerificationResult(
                verified=exists,
                reason="Folder verified on disk." if exists else "Expected folder does not exist.",
            )

        if action.action in {
            ActionType.CLICK, ActionType.DOUBLE_CLICK, ActionType.RIGHT_CLICK,
            ActionType.DRAG_AND_DROP, ActionType.TYPE_TEXT, ActionType.PRESS_KEY,
            ActionType.KEYBOARD_SHORTCUT, ActionType.SCROLL, ActionType.PASTE,
            ActionType.SELECT_TEXT,
        }:
            # A generic frame difference cannot prove a specific input's effect.
            return VerificationResult(
                verified=False,
                reason="Input outcome unconfirmed. Check the target before continuing.",
            )

        return VerificationResult(verified=True, reason="Action outcome verified.")
