"""OpenAI and OpenAI-compatible HTTP provider implementation."""

from __future__ import annotations

import json
from typing import Any

import httpx

from .base import BaseAIProvider, ProviderResponse, ToolCallResult
from .capabilities import CapabilityRegistry, ModelCapabilityInfo


class OpenAIProvider(BaseAIProvider):
    """OpenAI REST API adapter (also base for OpenRouter and Custom OpenAI-compatible)."""

    provider_type = "openai"

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        default_model: str = "gpt-4o-mini",
        timeout_seconds: float = 30.0,
        extra_headers: dict[str, str] | None = None,
        registry: CapabilityRegistry | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.timeout_seconds = timeout_seconds
        self.extra_headers = extra_headers or {}
        self.registry = registry or CapabilityRegistry()
        self._inflight: dict[str, httpx.AsyncClient] = {}

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        headers.update(self.extra_headers)
        return headers

    async def validate_connection(self) -> tuple[bool, str]:
        try:
            models = await self.list_models()
            return True, f"Connected ({len(models)} models available)."
        except Exception as exc:
            return False, f"Connection failed: {type(exc).__name__}"

    async def list_models(self) -> list[str]:
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.get(f"{self.base_url}/models", headers=self._headers())
            resp.raise_for_status()
            data = resp.json()
            return [m["id"] for m in data.get("data", []) if isinstance(m, dict) and "id" in m]

    def get_capabilities(self, model_id: str) -> ModelCapabilityInfo:
        return self.registry.get(self.provider_type, model_id)

    async def generate_text(
        self,
        prompt: str,
        *,
        model: str | None = None,
        system_prompt: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
    ) -> ProviderResponse:
        chosen = model or self.default_model
        messages: list[dict[str, Any]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": chosen,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
        return self._parse_chat_response(data, chosen)

    async def analyze_image(
        self,
        prompt: str,
        image_base64: str,
        *,
        mime_type: str = "image/jpeg",
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> ProviderResponse:
        chosen = model or self.default_model
        messages: list[dict[str, Any]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_base64}"}},
                ],
            }
        )
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json={"model": chosen, "messages": messages},
            )
            resp.raise_for_status()
            data = resp.json()
        return self._parse_chat_response(data, chosen)

    async def generate_structured_output(
        self,
        prompt: str,
        schema: dict[str, Any],
        *,
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> ProviderResponse:
        chosen = model or self.default_model
        messages: list[dict[str, Any]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": chosen,
            "messages": messages,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "ryndai_action", "schema": schema, "strict": True},
            },
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
        parsed = self._parse_chat_response(data, chosen)
        if parsed.text:
            parsed.structured = json.loads(parsed.text)
        return parsed

    async def execute_tool_call(
        self,
        prompt: str,
        tools: list[dict[str, Any]],
        *,
        model: str | None = None,
    ) -> ProviderResponse:
        chosen = model or self.default_model
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json={
                    "model": chosen,
                    "messages": [{"role": "user", "content": prompt}],
                    "tools": tools,
                },
            )
            resp.raise_for_status()
            data = resp.json()
        return self._parse_chat_response(data, chosen)

    def _parse_chat_response(self, data: dict[str, Any], model: str) -> ProviderResponse:
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        usage = data.get("usage") or {}
        tool_calls: list[ToolCallResult] = []
        for tc in message.get("tool_calls") or []:
            fn = tc.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            tool_calls.append(
                ToolCallResult(name=fn.get("name", ""), arguments=args, call_id=tc.get("id"))
            )
        return ProviderResponse(
            text=message.get("content") or "",
            tool_calls=tool_calls,
            input_tokens=int(usage.get("prompt_tokens", 0)),
            output_tokens=int(usage.get("completion_tokens", 0)),
            model=model,
            provider=self.provider_type,
        )
