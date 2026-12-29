"""In-memory and persistent task tracking."""

from __future__ import annotations

import uuid

from .interruption import TaskContext
from .state_machine import AgentState, AgentStateMachine


class TaskManager:
    def __init__(self) -> None:
        self._tasks: dict[str, TaskContext] = {}
        self._machines: dict[str, AgentStateMachine] = {}

    def create(self, objective: str, task_id: str | None = None) -> TaskContext:
        tid = task_id or f"task_{uuid.uuid4().hex[:10]}"
        ctx = TaskContext(task_id=tid, objective=objective)
        self._tasks[tid] = ctx
        self._machines[tid] = AgentStateMachine(AgentState.IDLE)
        return ctx

    def get(self, task_id: str) -> TaskContext | None:
        return self._tasks.get(task_id)

    def get_state(self, task_id: str) -> AgentState | None:
        fsm = self._machines.get(task_id)
        return fsm.state if fsm else None

    def set_state(self, task_id: str, state: AgentState) -> AgentState:
        return self._machines[task_id].transition(state)
