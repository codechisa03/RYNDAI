"""Task planner that converts objectives into validated StructuredActions."""

from __future__ import annotations

import json
import uuid
from typing import Any

from backend.providers.router import ProviderRouter

from .decision_engine import ActionType, StructuredAction
from .intent import RYNDAI_SYSTEM_PROMPT, build_contextual_prompt


_PLAN_SYSTEM_PROMPT = (
    f"{RYNDAI_SYSTEM_PROMPT} "
    "Return ONLY a JSON object with key 'steps' containing a list of validated desktop actions. "
    f"Allowed actions: {[a.value for a in ActionType]}."
)


class TaskPlanner:
    """Generates structured action plans via the configured AI provider."""

    def __init__(self, router: ProviderRouter) -> None:
        self.router = router

    async def create_plan(
        self,
        task_id: str,
        objective: str,
        observation: dict[str, Any],
    ) -> list[StructuredAction]:
        provider = self.router.get_active()
        ctx_payload = build_contextual_prompt(objective, observation)
        prompt = (
            f"Language: {ctx_payload['language']}\n"
            f"Objective: {ctx_payload['objective']}\n"
            f"Action Hints: {ctx_payload['action_hints']}\n"
            f"Screen Context: {json.dumps(ctx_payload['screen_context'])}\n"
            "Return JSON: {\"steps\": [{\"action\": \"...\", \"target\": {...}, "
            "\"parameters\": {...}, \"expected_result\": \"...\", \"confidence\": 0.9}]}"
        )
        schema = {
            "type": "object",
            "properties": {
                "steps": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "action": {"type": "string"},
                            "target": {"type": "object"},
                            "parameters": {"type": "object"},
                            "expected_result": {"type": "string"},
                            "confidence": {"type": "number"},
                        },
                        "required": ["action"],
                    },
                }
            },
            "required": ["steps"],
        }
        try:
            resp = await provider.generate_structured_output(
                prompt, schema, system_prompt=_PLAN_SYSTEM_PROMPT
            )
            raw_steps = (resp.structured or {}).get("steps", [])
        except NotImplementedError:
            resp = await provider.generate_text(prompt, system_prompt=_PLAN_SYSTEM_PROMPT)
            raw_steps = json.loads(resp.text).get("steps", [])

        actions: list[StructuredAction] = []
        obs_id = str(observation.get("observation_id", "obs_0"))
        for idx, item in enumerate(raw_steps):
            actions.append(
                StructuredAction(
                    task_id=task_id,
                    step_id=f"step_{idx + 1}_{uuid.uuid4().hex[:6]}",
                    observation_id=obs_id,
                    **item,
                )
            )
        return actions
