"""Independent local policy engine for validating desktop actions."""

from __future__ import annotations

from pydantic import BaseModel

from .permissions import OperatingMode, PermissionConfig

CONSEQUENTIAL_ACTIONS = {
    "delete_file",
    "permanently_delete",
    "send_message",
    "publish_content",
    "purchase",
    "financial_transaction",
    "install_software",
    "change_security_settings",
    "share_externally",
}

READ_ONLY_ACTIONS = {
    "observe",
    "read_visible_text",
    "read_file",
    "highlight_element",
    "draw_annotation",
    "wait_for_element",
    "verify_result",
    "ask_user",
    "complete_task",
    "stop_task",
}

MUTATING_ACTIONS = {
    "click",
    "double_click",
    "right_click",
    "drag_and_drop",
    "type_text",
    "press_key",
    "keyboard_shortcut",
    "paste",
    "create_file",
    "edit_file",
    "save_file",
    "create_folder",
    "rename_file",
    "move_file",
    "open_application",
    "open_url",
}


class PolicyDecision(BaseModel):
    allowed: bool
    requires_confirmation: bool
    reason: str


class PolicyEngine:
    """Evaluates every action independently of model-supplied flags."""

    def __init__(self, config: PermissionConfig) -> None:
        self.config = config

    def evaluate(
        self,
        action: str,
        target_app: str | None = None,
        target_path: str | None = None,
        effect_tag: str | None = None,
    ) -> PolicyDecision:
        if target_app and not self.config.is_app_allowed(target_app):
            return PolicyDecision(
                allowed=False,
                requires_confirmation=False,
                reason=f"Application '{target_app}' is blocked by permission policy.",
            )

        if target_path and self.config.is_path_restricted(target_path):
            return PolicyDecision(
                allowed=False,
                requires_confirmation=False,
                reason=f"Path '{target_path}' is inside a restricted folder.",
            )

        if self.config.mode == OperatingMode.OBSERVE and action not in {"observe", "read_visible_text", "read_file", "verify_result", "ask_user", "complete_task", "stop_task"}:
            return PolicyDecision(
                allowed=False,
                requires_confirmation=False,
                reason="Observe mode only permits reading shared content.",
            )

        if self.config.mode == OperatingMode.GUIDE and action not in READ_ONLY_ACTIONS:
            return PolicyDecision(
                allowed=False,
                requires_confirmation=False,
                reason="Guide mode only permits observation and visual highlighting. Switch to Assist to act.",
            )

        if action in CONSEQUENTIAL_ACTIONS or (
            effect_tag in {"pay", "delete", "send", "install", "security", "share"}
        ):
            return PolicyDecision(
                allowed=True,
                requires_confirmation=True,
                reason=f"Action '{action}' is consequential and requires explicit user confirmation.",
            )

        if self.config.mode in {OperatingMode.ASSIST, OperatingMode.ASSISTED} and action in MUTATING_ACTIONS:
            if action in {"click", "double_click", "right_click", "type_text", "press_key", "keyboard_shortcut"}:
                return PolicyDecision(
                    allowed=True,
                    requires_confirmation=True,
                    reason=f"Assisted mode requires confirmation before '{action}'.",
                )

        return PolicyDecision(
            allowed=True,
            requires_confirmation=False,
            reason="Permitted by local policy.",
        )
