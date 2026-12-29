"""Finite-state machine for the RYNDAI autonomous agent."""

from __future__ import annotations

from enum import Enum


class AgentState(str, Enum):
    IDLE = "IDLE"
    LISTENING = "LISTENING"
    OBSERVING = "OBSERVING"
    PLANNING = "PLANNING"
    VALIDATING = "VALIDATING"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    RECOVERING = "RECOVERING"
    WAITING_FOR_USER = "WAITING_FOR_USER"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


_TERMINAL_STATES = {AgentState.COMPLETED, AgentState.FAILED, AgentState.CANCELLED}


class AgentStateMachine:
    """Tracks and validates agent lifecycle transitions."""

    def __init__(self, initial: AgentState = AgentState.IDLE) -> None:
        self.state = initial
        self.history: list[AgentState] = [initial]

    def transition(self, target: AgentState) -> AgentState:
        if self.state in _TERMINAL_STATES and target not in {AgentState.IDLE, AgentState.LISTENING}:
            raise ValueError(f"Cannot transition from terminal state {self.state} to {target}")
        self.state = target
        self.history.append(target)
        return self.state

    def is_active(self) -> bool:
        return self.state not in _TERMINAL_STATES and self.state != AgentState.IDLE
