"""Text model provider interfaces and local config loading.

This module is model-free by default. Real external API calls are intentionally not
implemented here. `MockProvider` is deterministic for local testing.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


class ProviderConfigError(ValueError):
    """Raised for invalid provider configuration."""


@dataclass
class ProviderConfig:
    """Configuration for text generation providers."""

    provider: str = "mock"
    model: str = "mock-v1"
    temperature: float = 0.0
    max_tokens: int = 1024
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "ProviderConfig":
        data = data or {}
        if not isinstance(data, dict):
            raise ProviderConfigError("Provider config must be a JSON object/dict")
        provider = str(data.get("provider", "mock"))
        model = str(data.get("model", "mock-v1"))
        temperature = float(data.get("temperature", 0.0))
        max_tokens = int(data.get("max_tokens", 1024))
        known = {"provider", "model", "temperature", "max_tokens"}
        extra = {k: v for k, v in data.items() if k not in known}
        return cls(
            provider=provider,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            extra=extra,
        )


def load_provider_config(path: str | Path | None = None, overrides: dict[str, Any] | None = None) -> ProviderConfig:
    """Load provider config from JSON file, dict overrides, or defaults.

    Args:
        path: Optional path to a JSON config file.
        overrides: Optional dict merged over file/default values.

    Returns:
        ProviderConfig
    """
    data: dict[str, Any] = {}
    if path is not None:
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Provider config not found: {p}")
        with p.open("r", encoding="utf-8") as f:
            loaded = json.load(f)
        if not isinstance(loaded, dict):
            raise ProviderConfigError(f"Provider config must be a JSON object: {p}")
        data.update(loaded)
    if overrides:
        if not isinstance(overrides, dict):
            raise ProviderConfigError("overrides must be a dict")
        data.update(overrides)
    return ProviderConfig.from_dict(data)


@runtime_checkable
class TextModelProvider(Protocol):
    """Minimal protocol for text generation providers."""

    name: str

    def generate(self, prompt: str, *, system: str | None = None, **kwargs: Any) -> str:
        """Generate text for a prompt. Must be deterministic for MockProvider."""


class BaseTextProvider:
    """Small base class with shared config behavior."""

    name: str = "base"

    def __init__(self, config: ProviderConfig | None = None):
        self.config = config or ProviderConfig()

    def generate(self, prompt: str, *, system: str | None = None, **kwargs: Any) -> str:  # pragma: no cover - interface
        raise NotImplementedError


class MockProvider(BaseTextProvider):
    """Deterministic local provider for tests and offline scaffolding.

    No external calls. Output is derived from prompt + system + kwargs.
    """

    name = "mock"

    def __init__(self, config: ProviderConfig | None = None, responses: dict[str, str] | None = None):
        super().__init__(config=config or ProviderConfig(provider="mock", model="mock-v1"))
        self.responses = dict(responses or {})

    def _fingerprint(self, prompt: str, system: str | None, kwargs: dict[str, Any]) -> str:
        payload = {
            "model": self.config.model,
            "system": system or "",
            "prompt": prompt,
            "kwargs": kwargs,
        }
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:12]

    def generate(self, prompt: str, *, system: str | None = None, **kwargs: Any) -> str:
        if prompt in self.responses:
            return self.responses[prompt]
        fp = self._fingerprint(prompt, system, kwargs)
        preview = " ".join(prompt.strip().split())
        if len(preview) > 120:
            preview = preview[:117] + "..."
        return (
            f"[mock:{self.config.model}:{fp}] "
            f"system={system or 'none'} | prompt={preview}"
        )


class IcemanProvider(BaseTextProvider):
    """Stub provider - intentionally not implemented.

    This project must remain model-free by default. Before implementing any real
    Iceman API integration, verify official Iceman documentation, auth, endpoint
    contract, rate limits, and terms.
    """

    name = "iceman"

    def __init__(self, config: ProviderConfig | None = None):
        super().__init__(config=config or ProviderConfig(provider="iceman", model="iceman-verify-docs"))

    def generate(self, prompt: str, *, system: str | None = None, **kwargs: Any) -> str:
        raise NotImplementedError(
            "IcemanProvider is a stub. Verify official Iceman docs/contracts first; "
            "no real API calls are implemented in this model-free scaffolding."
        )


def create_provider(config: ProviderConfig | dict[str, Any] | None = None) -> TextModelProvider:
    """Factory for configured providers."""
    cfg = config if isinstance(config, ProviderConfig) else ProviderConfig.from_dict(config)
    provider = cfg.provider.lower().strip()
    if provider == "mock":
        return MockProvider(cfg)
    if provider == "iceman":
        return IcemanProvider(cfg)
    raise ProviderConfigError(
        f"Unsupported provider '{cfg.provider}'. Supported: mock, iceman (stub)."
    )
