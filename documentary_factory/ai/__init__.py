"""AI provider interfaces and prompt registry (model-free/local by default)."""

from .provider import TextModelProvider, MockProvider, IcemanProvider, load_provider_config, create_provider
from .prompt_registry import PromptRegistry, get_prompt

__all__ = [
    "TextModelProvider",
    "MockProvider",
    "IcemanProvider",
    "load_provider_config",
    "create_provider",
    "PromptRegistry",
    "get_prompt",
]
