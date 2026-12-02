from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .scene_spec import SceneSpec, ValidationError, validate_scene_dict


@dataclass
class Beat:
    beat_id: str
    description: str = ""
    intent: str = ""
    scenes: list[SceneSpec] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Beat":
        errors = validate_beat_dict(data)
        if errors:
            raise ValidationError("; ".join(errors))
        scenes = [SceneSpec.from_dict(s) for s in data.get("scenes", []) or []]
        return cls(
            beat_id=str(data.get("beat_id", "")),
            description=str(data.get("description", "") or ""),
            intent=str(data.get("intent", "") or ""),
            scenes=scenes,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "beat_id": self.beat_id,
            "description": self.description,
            "intent": self.intent,
            "scenes": [s.to_dict() for s in self.scenes],
        }


@dataclass
class Chapter:
    chapter_id: str
    title: str = ""
    summary: str = ""
    beats: list[Beat] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Chapter":
        errors = validate_chapter_dict(data)
        if errors:
            raise ValidationError("; ".join(errors))
        beats = [Beat.from_dict(b) for b in data.get("beats", []) or []]
        return cls(
            chapter_id=str(data.get("chapter_id", "")),
            title=str(data.get("title", "") or ""),
            summary=str(data.get("summary", "") or ""),
            beats=beats,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "chapter_id": self.chapter_id,
            "title": self.title,
            "summary": self.summary,
            "beats": [b.to_dict() for b in self.beats],
        }


@dataclass
class Project:
    project_id: str
    title: str = ""
    description: str = ""
    chapters: list[Chapter] = field(default_factory=list)
    scenes: list[SceneSpec] = field(default_factory=list)
    visual_style: dict[str, Any] | str = field(default_factory=dict)
    render_settings: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Project":
        errors = validate_project_dict(data)
        if errors:
            raise ValidationError("; ".join(errors))
        chapters = [Chapter.from_dict(c) for c in data.get("chapters", []) or []]
        scenes = [SceneSpec.from_dict(s) for s in data.get("scenes", []) or []]
        return cls(
            project_id=str(data.get("project_id", "")),
            title=str(data.get("title", "") or ""),
            description=str(data.get("description", "") or ""),
            chapters=chapters,
            scenes=scenes,
            visual_style=data.get("visual_style", {}) if data.get("visual_style") is not None else {},
            render_settings=dict(data.get("render_settings", {}) or {}),
            metadata=dict(data.get("metadata", {}) or {}),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "title": self.title,
            "description": self.description,
            "chapters": [c.to_dict() for c in self.chapters],
            "scenes": [s.to_dict() for s in self.scenes],
            "visual_style": self.visual_style,
            "render_settings": self.render_settings,
            "metadata": self.metadata,
        }

    def all_scenes(self) -> list[SceneSpec]:
        if self.scenes:
            return list(self.scenes)
        found: list[SceneSpec] = []
        for chapter in self.chapters:
            for beat in chapter.beats:
                found.extend(beat.scenes)
        return found


def validate_beat_dict(data: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["beat must be an object"]
    if "beat_id" not in data or not isinstance(data.get("beat_id"), str) or not str(data.get("beat_id")).strip():
        errors.append("beat.beat_id must be a non-empty string")
    for name in ["description", "intent"]:
        if name in data and data[name] is not None and not isinstance(data[name], str):
            errors.append(f"beat.{name} must be a string")
    scenes = data.get("scenes", [])
    if scenes is not None and not isinstance(scenes, list):
        errors.append("beat.scenes must be a list")
    elif isinstance(scenes, list):
        for i, scene in enumerate(scenes):
            for err in validate_scene_dict(scene):
                errors.append(f"beat.scenes[{i}]: {err}")
    return errors


def validate_chapter_dict(data: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["chapter must be an object"]
    if "chapter_id" not in data or not isinstance(data.get("chapter_id"), str) or not str(data.get("chapter_id")).strip():
        errors.append("chapter.chapter_id must be a non-empty string")
    for name in ["title", "summary"]:
        if name in data and data[name] is not None and not isinstance(data[name], str):
            errors.append(f"chapter.{name} must be a string")
    beats = data.get("beats", [])
    if beats is not None and not isinstance(beats, list):
        errors.append("chapter.beats must be a list")
    elif isinstance(beats, list):
        for i, beat in enumerate(beats):
            for err in validate_beat_dict(beat):
                errors.append(f"chapter.beats[{i}]: {err}")
    return errors


def validate_project_dict(data: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["project must be an object"]
    if "project_id" not in data or not isinstance(data.get("project_id"), str) or not str(data.get("project_id")).strip():
        errors.append("project.project_id must be a non-empty string")
    for name in ["title", "description"]:
        if name in data and data[name] is not None and not isinstance(data[name], str):
            errors.append(f"project.{name} must be a string")
    chapters = data.get("chapters", [])
    if chapters is not None and not isinstance(chapters, list):
        errors.append("project.chapters must be a list")
    elif isinstance(chapters, list):
        for i, chapter in enumerate(chapters):
            for err in validate_chapter_dict(chapter):
                errors.append(f"project.chapters[{i}]: {err}")
    scenes = data.get("scenes", [])
    if scenes is not None and not isinstance(scenes, list):
        errors.append("project.scenes must be a list")
    elif isinstance(scenes, list):
        for i, scene in enumerate(scenes):
            for err in validate_scene_dict(scene):
                errors.append(f"project.scenes[{i}]: {err}")
    if "render_settings" in data and data["render_settings"] is not None and not isinstance(data["render_settings"], dict):
        errors.append("project.render_settings must be an object")
    if "metadata" in data and data["metadata"] is not None and not isinstance(data["metadata"], dict):
        errors.append("project.metadata must be an object")
    has_chapters = isinstance(chapters, list) and len(chapters) > 0
    has_scenes = isinstance(scenes, list) and len(scenes) > 0
    if not has_chapters and not has_scenes:
        errors.append("project must include at least one chapter or top-level scene")
    return errors
