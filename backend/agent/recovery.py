"""Bounded error recovery and loop prevention."""

from __future__ import annotations

from .decision_engine import ActionType, StructuredAction


class RecoveryManager:
    """Tracks retries and prevents infinite recovery loops."""

    def __init__(self, max_retries_per_step: int = 2, max_consecutive_failures: int = 3) -> None:
        self.max_retries_per_step = max_retries_per_step
        self.max_consecutive_failures = max_consecutive_failures
        self._step_attempts: dict[str, int] = {}
        self._consecutive_failures = 0

    def record_failure(self, action: StructuredAction, error: str) -> tuple[bool, str]:
        self._consecutive_failures += 1
        if action.action not in {
            ActionType.READ_FILE, ActionType.READ_VISIBLE_TEXT,
            ActionType.WAIT_FOR_ELEMENT, ActionType.VERIFY_RESULT,
        }:
            return False, f"Action not repeated. {error}"
        attempts = self._step_attempts.get(action.step_id, 0) + 1
        self._step_attempts[action.step_id] = attempts

        if self._consecutive_failures >= self.max_consecutive_failures:
            return False, f"Halted after {self._consecutive_failures} consecutive failures: {error}"
        if attempts > self.max_retries_per_step:
            return False, f"Step {action.step_id} exceeded max retries ({self.max_retries_per_step}): {error}"
        return True, f"Retrying step {action.step_id} (attempt {attempts}/{self.max_retries_per_step})."

    def record_success(self) -> None:
        self._consecutive_failures = 0
