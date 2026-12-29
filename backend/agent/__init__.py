"""Autonomous agent subsystem for RYNDAI."""

from .decision_engine import ActionTarget, ActionType, StructuredAction
from .interruption import InterruptionHandler
from .planner import TaskPlanner
from .recovery import RecoveryManager
from .state_machine import AgentState, AgentStateMachine
from .task_manager import TaskContext, TaskManager
from .verifier import ActionVerifier

# Defer the orchestrator until automation has finished importing the action types.
def __getattr__(name):
    if name == "AgentOrchestrator":
        from .orchestrator import AgentOrchestrator
        return AgentOrchestrator
    raise AttributeError(name)


__all__ = [
    "ActionTarget",
    "ActionType",
    "ActionVerifier",
    "AgentOrchestrator",
    "AgentState",
    "AgentStateMachine",
    "InterruptionHandler",
    "RecoveryManager",
    "StructuredAction",
    "TaskContext",
    "TaskManager",
    "TaskPlanner",
]
