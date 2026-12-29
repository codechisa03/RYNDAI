"""Live interruption, replanning, and physical user takeover handling."""

from __future__ import annotations

from dataclasses import dataclass, field

from .decision_engine import StructuredAction


@dataclass
class TaskContext:
    task_id: str
    objective: str
    completed_steps: list[StructuredAction] = field(default_factory=list)
    pending_steps: list[StructuredAction] = field(default_factory=list)
    failed_steps: list[tuple[StructuredAction, str]] = field(default_factory=list)
    paused: bool = False
    cancelled: bool = False
    takeover_detected: bool = False


class InterruptionHandler:
    """Handles mid-task user corrections and physical mouse/keyboard takeover."""

    def apply_correction(
        self,
        ctx: TaskContext,
        new_instruction: str,
        replacement_steps: list[StructuredAction],
    ) -> TaskContext:
        """Preserve completed relevant work, cancel outdated pending steps, and splice new plan."""
        ctx.objective = f"{ctx.objective} | Updated: {new_instruction}"
        ctx.pending_steps = list(replacement_steps)
        return ctx

    def handle_physical_takeover(self, ctx: TaskContext) -> TaskContext:
        """Yield control immediately when physical mouse/keyboard input is detected."""
        ctx.takeover_detected = True
        ctx.paused = True
        return ctx
