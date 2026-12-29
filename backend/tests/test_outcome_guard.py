import asyncio
import pytest
from backend.agent.decision_engine import ActionType, StructuredAction
from backend.agent.recovery import RecoveryManager
from backend.agent.verifier import ActionVerifier


@pytest.mark.parametrize("kind", ["click", "drag_and_drop", "type_text", "press_key"])
def test_dispatch_receipt_is_not_evidence(kind):
    step = StructuredAction(task_id="t", step_id="s", action=ActionType(kind))
    result = asyncio.run(ActionVerifier().verify(step, {"ok": True}))
    assert not result.verified


@pytest.mark.parametrize("kind", ["click", "drag_and_drop", "type_text", "save_file"])
def test_uncertain_writes_never_replay(kind):
    step = StructuredAction(task_id="t", step_id="s", action=ActionType(kind))
    retry, _ = RecoveryManager().record_failure(step, "uncertain")
    assert not retry
