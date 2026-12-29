"""Common abstract interface for all AI providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, AsyncIterator

from pydantic import BaseModel

from .capabilities import ModelCapabilityInfo


class ToolCallResult(BaseModel):
    name: str
    arguments: dict[str, Any]
    call_id: str | None = None


class ProviderResponse(BaseModel):
    text: str = ""
    structured: dict[str, Any] | None = None
    tool_calls: list[ToolCallResult] = []
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""
    provider: str = ""


class BaseAIProvider(ABC):
    """Provider-independent interface."""

    provider_type: str = "base"

    @abstractmethod
    async def validate_connection(self) -> tuple[bool, str]:
        """Verify credentials and reachability."""

    @abstractmethod
    async def list_models(self) -> list[str]:
        """Dynamically list available models from the provider."""

    @abstractmethod
    def get_capabilities(self, model_id: str) -> ModelCapabilityInfo:
        """Return capabilities for the specified model."""

    @abstractmethod
    async def generate_text(
        self,
        prompt: str,
        *,
        model: str | None = None,
        system_prompt: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
    ) -> ProviderResponse:
        """Generate a text completion."""

    async def analyze_image(
        self,
        prompt: str,
        image_base64: str,
        *,
        mime_type: str = "image/jpeg",
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> ProviderResponse:
        raise NotImplementedError(f"{self.provider_type} does not support image analysis.")

    async def stream_response(
        self,
        prompt: str,
        *,
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> AsyncIterator[str]:
        resp = await self.generate_text(prompt, model=model, system_prompt=system_prompt)
        yield resp.text

    async def generate_structured_output(
        self,
        prompt: str,
        schema: dict[str, Any],
        *,
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> ProviderResponse:
        raise NotImplementedError(f"{self.provider_type} does not support structured output.")

    async def execute_tool_call(
        self,
        prompt: str,
        tools: list[dict[str, Any]],
        *,
        model: str | None = None,
    ) -> ProviderResponse:
        raise NotImplementedError(f"{self.provider_type} does not support tool calling.")

    async def stream_audio(self, *_args: Any, **_kwargs: Any) -> AsyncIterator[bytes]:
        raise NotImplementedError(f"{self.provider_type} does not support audio streaming.")
        yield b""  # pragma: no cover

    async def cancel_request(self, request_id: str) -> bool:
        return False

    def estimate_cost(self, model_id: str, input_tokens: int, output_tokens: int) -> float:
        caps = self.get_capabilities(model_id)
        return (
            (input_tokens / 1_000_000.0) * caps.input_cost_per_1m
            + (output_tokens / 1_000_000.0) * caps.output_cost_per_1m
        )
