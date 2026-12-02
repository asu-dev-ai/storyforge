"""Provider adapter stubs for external video/image generation backends.

This repo defaults to local `storyforge` (skia + ffmpeg). External providers
are optional and require API keys/secrets; they are not enabled by default.
"""
from __future__ import annotations
import os

SUPPORTED = ["storyforge", "seedance", "veo", "kling", "runway"]

def provider_ready(name: str, cfg: dict) -> tuple[bool, str]:
    if name == "storyforge":
        return True, "local"
    p = (cfg.get("providers") or {}).get(name, {})
    env = p.get("env")
    if env and os.environ.get(env):
        return False, f"{name} configured but adapter not implemented yet"
    return False, f"missing {env or 'API key'}"

def render_shot_external(provider: str, shot: dict, out_path: str, cfg: dict):
    raise NotImplementedError(
        f"External provider '{provider}' adapter is a stub. "
        "Implement provider_render.py adapter for your chosen API."
    )
