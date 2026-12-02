"""Versioned prompt templates for documentary factory AI stages.

Stages:
- idea_understanding
- scriptwriter
- scene_director

Templates are local data (py dicts) and can be exported to JSON. No model calls.
"""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PromptTemplate:
    stage: str
    version: str
    description: str
    system: str
    user_template: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]


# Simple versioned prompt templates. Add new versions; keep old versions immutable.
PROMPT_TEMPLATES: dict[str, dict[str, dict[str, Any]]] = {
    "idea_understanding": {
        "v1": {
            "stage": "idea_understanding",
            "version": "v1",
            "description": "Normalize a raw idea into a structured documentary brief.",
            "system": (
                "You are a documentary development assistant. "
                "Extract intent, audience, scope, factual constraints, and tone. "
                "Do not invent facts; mark unknowns explicitly."
            ),
            "user_template": (
                "Create a structured documentary brief from this idea.\n\n"
                "Idea: {idea}\n"
                "Target audience: {audience}\n"
                "Target duration minutes: {duration_minutes}\n"
                "Category hint: {category_hint}\n\n"
                "Return JSON with keys: title_working, logline, audience, tone, "
                "key_questions, must_include_facts, assumptions, risks, "
                "suggested_category, suggested_template_variant."
            ),
            "input_schema": {
                "type": "object",
                "required": ["idea"],
                "properties": {
                    "idea": {"type": "string"},
                    "audience": {"type": "string", "default": "general"},
                    "duration_minutes": {"type": "number", "default": 10},
                    "category_hint": {"type": "string", "default": ""},
                },
            },
            "output_schema": {
                "type": "object",
                "required": [
                    "title_working",
                    "logline",
                    "key_questions",
                    "suggested_category",
                ],
            },
        }
    },
    "scriptwriter": {
        "v1": {
            "stage": "scriptwriter",
            "version": "v1",
            "description": "Turn a brief into a chaptered documentary script draft.",
            "system": (
                "You are a documentary scriptwriter. "
                "Write clear narration, chapter structure, and on-screen text cues. "
                "Keep claims attributable; flag claims needing citations."
            ),
            "user_template": (
                "Write a documentary script draft using this brief and template.\n\n"
                "Brief JSON:\n{brief_json}\n\n"
                "Category template JSON:\n{template_json}\n\n"
                "Constraints:\n- Duration minutes: {duration_minutes}\n"
                "- Style variant: {variant_id}\n\n"
                "Return JSON with keys: title, hook, chapters, narration_script, "
                "on_screen_text, citations_needed, estimated_runtime_seconds."
            ),
            "input_schema": {
                "type": "object",
                "required": ["brief_json", "template_json"],
                "properties": {
                    "brief_json": {"type": "object"},
                    "template_json": {"type": "object"},
                    "duration_minutes": {"type": "number", "default": 10},
                    "variant_id": {"type": "string", "default": ""},
                },
            },
            "output_schema": {
                "type": "object",
                "required": ["title", "chapters", "narration_script"],
            },
        }
    },
    "scene_director": {
        "v1": {
            "stage": "scene_director",
            "version": "v1",
            "description": "Break a script into scene-level visual/audio/render instructions.",
            "system": (
                "You are a documentary scene director. "
                "Convert script chapters into scene plans with visuals, motion, camera, "
                "transitions, audio cues, and on-screen graphics. "
                "Be concrete and production-oriented."
            ),
            "user_template": (
                "Create a scene plan from this script and category template.\n\n"
                "Script JSON:\n{script_json}\n\n"
                "Category template JSON:\n{template_json}\n\n"
                "Return JSON with key 'scenes', where each scene has: scene_id, chapter, "
                "goal, narration, visual_prompt, motion_preset, camera_movement, "
                "transition_in, transition_out, sound_design, infographic_style, "
                "duration_seconds, retry_policy."
            ),
            "input_schema": {
                "type": "object",
                "required": ["script_json", "template_json"],
                "properties": {
                    "script_json": {"type": "object"},
                    "template_json": {"type": "object"},
                },
            },
            "output_schema": {
                "type": "object",
                "required": ["scenes"],
            },
        }
    },
}


class PromptRegistryError(KeyError):
    """Raised when a prompt stage/version is missing."""


class PromptRegistry:
    """Access and render versioned prompt templates."""

    def __init__(self, templates: dict[str, dict[str, dict[str, Any]]] | None = None):
        self._templates = deepcopy(templates or PROMPT_TEMPLATES)

    def stages(self) -> list[str]:
        return sorted(self._templates.keys())

    def versions(self, stage: str) -> list[str]:
        if stage not in self._templates:
            raise PromptRegistryError(f"Unknown prompt stage: {stage}")
        return sorted(self._templates[stage].keys())

    def get(self, stage: str, version: str = "latest") -> PromptTemplate:
        if stage not in self._templates:
            raise PromptRegistryError(f"Unknown prompt stage: {stage}")
        versions = self._templates[stage]
        if version == "latest":
            version = sorted(versions.keys())[-1]
        if version not in versions:
            raise PromptRegistryError(f"Unknown prompt version '{version}' for stage '{stage}'")
        raw = versions[version]
        return PromptTemplate(**deepcopy(raw))

    def render(self, stage: str, *, version: str = "latest", **kwargs: Any) -> dict[str, str]:
        tpl = self.get(stage, version=version)
        try:
            user = tpl.user_template.format(**kwargs)
        except KeyError as e:
            raise KeyError(f"Missing prompt variable for {stage}@{tpl.version}: {e.args[0]}") from e
        return {
            "stage": tpl.stage,
            "version": tpl.version,
            "system": tpl.system,
            "user": user,
        }

    def to_dict(self) -> dict[str, dict[str, dict[str, Any]]]:
        return deepcopy(self._templates)

    def save_json(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)
            f.write("\n")
        return p

    @classmethod
    def load_json(cls, path: str | Path) -> "PromptRegistry":
        p = Path(path)
        with p.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError(f"Prompt registry JSON must be an object: {p}")
        return cls(templates=data)


def get_prompt(stage: str, version: str = "latest") -> PromptTemplate:
    return PromptRegistry().get(stage, version=version)
