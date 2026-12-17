"""Provider capability, skill and workflow metadata registry."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from omni_scraper.paths import CONFIG_DIR

DEFAULT_REGISTRY_PATH = CONFIG_DIR / "provider_registry.json"


class ProviderCapability(BaseModel):
    """One upstream provider and its current Omni coverage."""

    model_config = ConfigDict(extra="allow")

    display_name: str
    status: str
    transport: str
    endpoints: dict[str, str] = Field(default_factory=dict)
    auth: dict[str, Any] = Field(default_factory=dict)
    capabilities: list[str] = Field(default_factory=list)
    workflows: list[str] = Field(default_factory=list)
    skills: list[dict[str, Any]] = Field(default_factory=list)
    docs: list[str] = Field(default_factory=list)
    repository: str | None = None
    current_omni_coverage: str = ""


class ProviderRegistry(BaseModel):
    """Versioned registry loaded from ``omni_scraper/config/provider_registry.json``."""

    version: str
    updated: str
    providers: dict[str, ProviderCapability]

    def get(self, provider_id: str) -> ProviderCapability:
        normalized = provider_id.strip().casefold()
        if normalized not in self.providers:
            available = ", ".join(sorted(self.providers))
            raise KeyError(f"Unknown provider {provider_id!r}. Available: {available}")
        return self.providers[normalized]

    def names(self) -> list[str]:
        return list(self.providers)

    def manifest(self, provider_id: str | None = None) -> dict[str, Any]:
        """Return serializable provider metadata."""

        if provider_id:
            selected = {provider_id.strip().casefold(): self.get(provider_id)}
        else:
            selected = self.providers
        payload: dict[str, Any] = {"version": self.version, "updated": self.updated, "providers": {}}
        for key, provider in selected.items():
            item = provider.model_dump(mode="json")
            payload["providers"][key] = item
        return payload


def load_provider_registry(path: str | Path = DEFAULT_REGISTRY_PATH) -> ProviderRegistry:
    """Load and validate the public provider registry."""

    return ProviderRegistry.model_validate_json(Path(path).read_text(encoding="utf-8"))


def provider_manifest(provider_id: str | None = None) -> dict[str, Any]:
    """Convenience helper used by CLI and MCP."""

    return load_provider_registry().manifest(provider_id)
