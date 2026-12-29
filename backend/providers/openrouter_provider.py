"""OpenRouter, Ollama, and Custom OpenAI-compatible provider adapters."""

from __future__ import annotations

import httpx

from .capabilities import CapabilityRegistry
from .openai_provider import OpenAIProvider


class OpenRouterProvider(OpenAIProvider):
    provider_type = "openrouter"

    def __init__(
        self,
        api_key: str,
        default_model: str = "openai/gpt-4o-mini",
        timeout_seconds: float = 30.0,
        registry: CapabilityRegistry | None = None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            base_url="https://openrouter.ai/api/v1",
            default_model=default_model,
            timeout_seconds=timeout_seconds,
            extra_headers={"HTTP-Referer": "https://ryndai.local", "X-Title": "RYNDAI"},
            registry=registry,
        )


class CustomOpenAIProvider(OpenAIProvider):
    provider_type = "custom"

    def __init__(
        self,
        api_key: str,
        base_url: str,
        default_model: str,
        timeout_seconds: float = 30.0,
        registry: CapabilityRegistry | None = None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            base_url=base_url,
            default_model=default_model,
            timeout_seconds=timeout_seconds,
            registry=registry,
        )


class OllamaProvider(OpenAIProvider):
    provider_type = "ollama"

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        default_model: str = "qwen2.5-vl:7b",
        timeout_seconds: float = 60.0,
        registry: CapabilityRegistry | None = None,
    ) -> None:
        self._ollama_root = base_url.rstrip("/")
        super().__init__(
            api_key="",
            base_url=f"{self._ollama_root}/v1",
            default_model=default_model,
            timeout_seconds=timeout_seconds,
            registry=registry,
        )

    async def list_models(self) -> list[str]:
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.get(f"{self._ollama_root}/api/tags")
            resp.raise_for_status()
            data = resp.json()
            return [m["name"] for m in data.get("models", []) if isinstance(m, dict) and "name" in m]
