"""Main autonomous agent orchestrator."""

from __future__ import annotations

from typing import Any, Awaitable, Callable

from backend.automation.tool_registry import ToolRegistry
from backend.security.emergency_stop import EmergencyStopController
from backend.security.policy_engine import PolicyEngine

from .decision_engine import StructuredAction
from .interruption import InterruptionHandler, TaskContext
from .planner import TaskPlanner
from .recovery import RecoveryManager
from .state_machine import AgentState
from .task_manager import TaskManager
from .verifier import ActionVerifier

EventEmitter = Callable[[dict[str, Any]], Awaitable[None]]


class AgentOrchestrator:
    """Executes the 15-step autonomous perception-plan-validate-execute-verify loop."""

    def __init__(
        self,
        planner: TaskPlanner,
        policy: PolicyEngine,
        tools: ToolRegistry,
        emergency_stop: EmergencyStopController,
        verifier: ActionVerifier | None = None,
        recovery: RecoveryManager | None = None,
        task_manager: TaskManager | None = None,
        emit_event: EventEmitter | None = None,
    ) -> None:
        self.planner = planner
        self.policy = policy
        self.tools = tools
        self.emergency_stop = emergency_stop
        self.verifier = verifier or ActionVerifier()
        self.recovery = recovery or RecoveryManager()
        self.tasks = task_manager or TaskManager()
        self.interruption = InterruptionHandler()
        self.emit_event = emit_event
        self._pending_approvals: dict[str, StructuredAction] = {}

    async def _emit(self, event_type: str, payload: dict[str, Any]) -> None:
        if self.emit_event:
            await self.emit_event({"type": event_type, **payload})

    async def run_task(
        self,
        objective: str,
        observation: dict[str, Any],
        *,
        task_id: str | None = None,
        precomputed_steps: list[StructuredAction] | None = None,
    ) -> TaskContext:
        ctx = self.tasks.create(objective, task_id=task_id)
        if self.emergency_stop.is_stopped:
            self.tasks.set_state(ctx.task_id, AgentState.CANCELLED)
            ctx.cancelled = True
            return ctx

        self.tasks.set_state(ctx.task_id, AgentState.PLANNING)
        await self._emit("task_state", {"task_id": ctx.task_id, "state": AgentState.PLANNING.value})

        steps = (
            list(precomputed_steps)
            if precomputed_steps is not None
            else await self.planner.create_plan(ctx.task_id, objective, observation)
        )
        ctx.pending_steps = steps

        while ctx.pending_steps:
            if self.emergency_stop.is_stopped or ctx.cancelled:
                self.tasks.set_state(ctx.task_id, AgentState.CANCELLED)
                await self._emit("task_state", {"task_id": ctx.task_id, "state": AgentState.CANCELLED.value})
                return ctx

            if ctx.paused:
                self.tasks.set_state(ctx.task_id, AgentState.PAUSED)
                await self._emit("task_state", {"task_id": ctx.task_id, "state": AgentState.PAUSED.value})
                return ctx

            step = ctx.pending_steps.pop(0)
            self.tasks.set_state(ctx.task_id, AgentState.VALIDATING)
            decision = self.policy.evaluate(
                action=step.action.value,
                target_app=step.target.application,
                target_path=step.target.path,
                effect_tag=step.effect_tag,
            )
            if not decision.allowed:
                ctx.failed_steps.append((step, decision.reason))
                self.tasks.set_state(ctx.task_id, AgentState.FAILED)
                await self._emit("task_failed", {"task_id": ctx.task_id, "reason": decision.reason})
                return ctx

            if decision.requires_confirmation:
                self._pending_approvals[step.step_id] = step
                self.tasks.set_state(ctx.task_id, AgentState.WAITING_FOR_USER)
                await self._emit(
                    "approval_required",
                    {"task_id": ctx.task_id, "step_id": step.step_id, "reason": decision.reason},
                )
                return ctx

            ok = await self._execute_and_verify(ctx, step)
            if not ok:
                return ctx

        self.tasks.set_state(ctx.task_id, AgentState.COMPLETED)
        await self._emit("task_state", {"task_id": ctx.task_id, "state": AgentState.COMPLETED.value})
        return ctx

    async def approve_step(self, task_id: str, step_id: str) -> TaskContext:
        ctx = self.tasks.get(task_id)
        if not ctx or step_id not in self._pending_approvals:
            raise KeyError("Approval request not found.")
        step = self._pending_approvals.pop(step_id)
        await self._execute_and_verify(ctx, step)
        if not ctx.pending_steps and not ctx.failed_steps and not ctx.cancelled:
            self.tasks.set_state(ctx.task_id, AgentState.COMPLETED)
        return ctx

    async def _execute_and_verify(self, ctx: TaskContext, step: StructuredAction) -> bool:
        self.tasks.set_state(ctx.task_id, AgentState.EXECUTING)
        result = await self.tools.execute(step)
        self.tasks.set_state(ctx.task_id, AgentState.VERIFYING)
        verdict = await self.verifier.verify(step, result)
        if verdict.verified:
            self.recovery.record_success()
            ctx.completed_steps.append(step)
            await self._emit("step_completed", {"task_id": ctx.task_id, "step_id": step.step_id})
            return True

        self.tasks.set_state(ctx.task_id, AgentState.RECOVERING)
        should_retry, msg = self.recovery.record_failure(step, verdict.reason)
        if should_retry:
            ctx.pending_steps.insert(0, step)
            return True
        ctx.failed_steps.append((step, msg))
        self.tasks.set_state(ctx.task_id, AgentState.FAILED)
        await self._emit("task_failed", {"task_id": ctx.task_id, "reason": msg})
        return False
