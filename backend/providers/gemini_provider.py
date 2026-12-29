"""Google Gemini REST API provider implementation."""

from __future__ import annotations

import json
from typing import Any

import httpx

from .base import BaseAIProvider, ProviderResponse
from .capabilities import CapabilityRegistry, ModelCapabilityInfo


class GeminiProvider(BaseAIProvider):
    provider_type = "gemini"

    def __init__(
        self,
        api_key: str,
        default_model: str = "gemini-2.5-flash",
        timeout_seconds: float = 30.0,
        registry: CapabilityRegistry | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"
        self.default_model = default_model
        self.timeout_seconds = timeout_seconds
        self.registry = registry or CapabilityRegistry()

    async def validate_connection(self) -> tuple[bool, str]:
        try:
            models = await self.list_models()
            return True, f"Connected ({len(models)} models available)."
        except Exception as exc:
            return False, f"Connection failed: {type(exc).__name__}"

    async def list_models(self) -> list[str]:
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.get(
                f"{self.base_url}/models",
                headers={"x-goog-api-key": self.api_key},
            )
            resp.raise_for_status()
            data = resp.json()
            return [
                m["name"].replace("models/", "")
                for m in data.get("models", [])
                if isinstance(m, dict) and "name" in m
            ]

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
        body: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
        }
        if system_prompt:
            body["systemInstruction"] = {"parts": [{"text": system_prompt}]}
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(
                f"{self.base_url}/models/{chosen}:generateContent",
                headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
        return self._parse_response(data, chosen)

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
        body: dict[str, Any] = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": prompt},
                        {"inlineData": {"mimeType": mime_type, "data": image_base64}},
                    ],
                }
            ]
        }
        if system_prompt:
            body["systemInstruction"] = {"parts": [{"text": system_prompt}]}
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(
                f"{self.base_url}/models/{chosen}:generateContent",
                headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
        return self._parse_response(data, chosen)

    async def generate_structured_output(
        self,
        prompt: str,
        schema: dict[str, Any],
        *,
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> ProviderResponse:
        chosen = model or self.default_model
        body: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseSchema": schema,
            },
        }
        if system_prompt:
            body["systemInstruction"] = {"parts": [{"text": system_prompt}]}
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(
                f"{self.base_url}/models/{chosen}:generateContent",
                headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
        parsed = self._parse_response(data, chosen)
        if parsed.text:
            parsed.structured = json.loads(parsed.text)
        return parsed

    def _parse_response(self, data: dict[str, Any], model: str) -> ProviderResponse:
        candidates = data.get("candidates") or [{}]
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
        usage = data.get("usageMetadata") or {}
        return ProviderResponse(
            text=text,
            input_tokens=int(usage.get("promptTokenCount", 0)),
            output_tokens=int(usage.get("candidatesTokenCount", 0)),
            model=model,
            provider=self.provider_type,
        )
