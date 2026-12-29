"""Provider router enforcing local-only and explicit fallback consent."""

from __future__ import annotations

from .base import BaseAIProvider
from .capabilities import CapabilityRegistry


class ProviderRouter:
    """Selects active provider and enforces capability and privacy rules."""

    def __init__(self, registry: CapabilityRegistry | None = None) -> None:
        self._providers: dict[str, BaseAIProvider] = {}
        self._active_id: str | None = None
        self._backup_id: str | None = None
        self.allow_backup_fallback: bool = False
        self.local_only: bool = False
        self.registry = registry or CapabilityRegistry()

    def register(self, provider_id: str, provider: BaseAIProvider, *, make_active: bool = False) -> None:
        self._providers[provider_id] = provider
        if make_active or self._active_id is None:
            self._active_id = provider_id

    def set_active(self, provider_id: str) -> None:
        if provider_id not in self._providers:
            raise KeyError(f"Unknown provider '{provider_id}'")
        self._active_id = provider_id

    def set_backup(self, provider_id: str | None, *, consent: bool = False) -> None:
        if provider_id and provider_id not in self._providers:
            raise KeyError(f"Unknown backup provider '{provider_id}'")
        self._backup_id = provider_id
        self.allow_backup_fallback = consent

    def get_active(self) -> BaseAIProvider:
        if not self._active_id or self._active_id not in self._providers:
            raise RuntimeError("No AI provider configured.")
        provider = self._providers[self._active_id]
        if self.local_only and provider.provider_type != "ollama":
            raise PermissionError("Local-only mode is enabled; cloud providers are blocked.")
        return provider

    def get_backup(self) -> BaseAIProvider | None:
        if not self.allow_backup_fallback or not self._backup_id:
            return None
        provider = self._providers.get(self._backup_id)
        if provider and self.local_only and provider.provider_type != "ollama":
            return None
        return provider

    def list_registered(self) -> list[str]:
        return list(self._providers.keys())
