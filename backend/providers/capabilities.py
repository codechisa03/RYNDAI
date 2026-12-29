"""Model capability registry and capability warnings."""

from __future__ import annotations

from pydantic import BaseModel


class ModelCapabilityInfo(BaseModel):
    model_id: str
    provider_type: str
    supports_vision: bool = False
    supports_audio_in: bool = False
    supports_audio_out: bool = False
    supports_video_stream: bool = False
    supports_tools: bool = True
    supports_structured_output: bool = True
    context_window: int = 32768
    input_cost_per_1m: float = 0.0
    output_cost_per_1m: float = 0.0
    rate_limit_rpm: int | None = None


class CapabilityRegistry:
    """Stores and infers model capabilities without hardcoding outdated model lists."""

    def __init__(self) -> None:
        self._overrides: dict[str, ModelCapabilityInfo] = {}

    def register(self, info: ModelCapabilityInfo) -> None:
        self._overrides[info.model_id] = info

    def get(self, provider_type: str, model_id: str) -> ModelCapabilityInfo:
        if model_id in self._overrides:
            return self._overrides[model_id]
        lower = model_id.lower()
        vision = any(
            k in lower
            for k in ("vl", "vision", "4o", "gpt-5", "gpt-6", "gemini", "claude-3", "claude-4", "claude-5", "llava", "minicpm")
        )
        audio_in = any(k in lower for k in ("realtime", "live", "audio", "gemini-2", "gemini-3", "gemini-4"))
        audio_out = any(k in lower for k in ("realtime", "live", "audio"))
        video_stream = "live" in lower and "gemini" in lower
        return ModelCapabilityInfo(
            model_id=model_id,
            provider_type=provider_type,
            supports_vision=vision,
            supports_audio_in=audio_in,
            supports_audio_out=audio_out,
            supports_video_stream=video_stream,
            supports_tools=True,
            supports_structured_output=provider_type != "ollama" or "instruct" in lower,
            context_window=128000 if ("gemini" in lower or "gpt" in lower or "claude" in lower) else 32768,
        )

    def check_vision_support(self, provider_type: str, model_id: str) -> str | None:
        """Return a user-facing warning if the model does not support vision."""
        caps = self.get(provider_type, model_id)
        if not caps.supports_vision:
            return (
                f"Model '{model_id}' ({provider_type}) does not advertise vision support. "
                "Screen observation will rely on accessibility tree and OCR only."
            )
        return None
