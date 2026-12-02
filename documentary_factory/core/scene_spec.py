from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


class ValidationError(ValueError):
    """Raised when a SceneSpec or project payload fails validation."""


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _require(condition: bool, errors: list[str], message: str) -> None:
    if not condition:
        errors.append(message)


def _expect_type(value: Any, expected: type | tuple[type, ...], name: str, errors: list[str]) -> None:
    if not isinstance(value, expected):
        if isinstance(expected, tuple):
            expected_name = "/".join(t.__name__ for t in expected)
        else:
            expected_name = expected.__name__
        errors.append(f"{name} must be {expected_name}, got {type(value).__name__}")


@dataclass
class SceneSpec:
    scene_id: str
    duration_s: float
    narration: str = ""
    environment: str = ""
    background: str = ""
    characters: list[Any] = field(default_factory=list)
    objects: list[Any] = field(default_factory=list)
    positions: dict[str, Any] | list[Any] = field(default_factory=dict)
    poses: dict[str, Any] | list[Any] = field(default_factory=dict)
    actions: list[Any] = field(default_factory=list)
    expressions: dict[str, Any] | list[Any] = field(default_factory=dict)
    camera: dict[str, Any] | str = field(default_factory=dict)
    lighting: dict[str, Any] | str = field(default_factory=dict)
    motion_effects: list[Any] = field(default_factory=list)
    transitions: dict[str, Any] | list[Any] = field(default_factory=dict)
    sfx_cues: list[Any] = field(default_factory=list)
    asset_refs: dict[str, Any] | list[Any] = field(default_factory=dict)
    visual_style: dict[str, Any] | str = field(default_factory=dict)
    render_settings: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SceneSpec":
        errors = validate_scene_dict(data)
        if errors:
            raise ValidationError("; ".join(errors))
        return cls(
            scene_id=str(data["scene_id"]),
            duration_s=float(data["duration_s"]),
            narration=str(data.get("narration", "") or ""),
            environment=str(data.get("environment", "") or ""),
            background=str(data.get("background", "") or ""),
            characters=list(data.get("characters", []) or []),
            objects=list(data.get("objects", []) or []),
            positions=data.get("positions", {}) if data.get("positions") is not None else {},
            poses=data.get("poses", {}) if data.get("poses") is not None else {},
            actions=list(data.get("actions", []) or []),
            expressions=data.get("expressions", {}) if data.get("expressions") is not None else {},
            camera=data.get("camera", {}) if data.get("camera") is not None else {},
            lighting=data.get("lighting", {}) if data.get("lighting") is not None else {},
            motion_effects=list(data.get("motion_effects", []) or []),
            transitions=data.get("transitions", {}) if data.get("transitions") is not None else {},
            sfx_cues=list(data.get("sfx_cues", []) or []),
            asset_refs=data.get("asset_refs", {}) if data.get("asset_refs") is not None else {},
            visual_style=data.get("visual_style", {}) if data.get("visual_style") is not None else {},
            render_settings=dict(data.get("render_settings", {}) or {}),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def validate(self) -> None:
        errors = validate_scene_dict(self.to_dict())
        if errors:
            raise ValidationError("; ".join(errors))


SCENE_REQUIRED_FIELDS = ["scene_id", "duration_s"]


def validate_scene_dict(data: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["scene must be an object"]

    for key in SCENE_REQUIRED_FIELDS:
        if key not in data:
            errors.append(f"missing required field: {key}")

    if "scene_id" in data:
        _expect_type(data["scene_id"], str, "scene_id", errors)
        if isinstance(data["scene_id"], str) and not data["scene_id"].strip():
            errors.append("scene_id must be a non-empty string")

    if "duration_s" in data:
        if not _is_number(data["duration_s"]):
            errors.append(f"duration_s must be a number, got {type(data['duration_s']).__name__}")
        elif float(data["duration_s"]) <= 0:
            errors.append("duration_s must be > 0")

    string_fields = ["narration", "environment", "background"]
    for name in string_fields:
        if name in data and data[name] is not None and not isinstance(data[name], str):
            errors.append(f"{name} must be a string")

    list_fields = ["characters", "objects", "actions", "motion_effects", "sfx_cues"]
    for name in list_fields:
        if name in data and data[name] is not None and not isinstance(data[name], list):
            errors.append(f"{name} must be a list")

    dict_or_list_fields = ["positions", "poses", "expressions", "transitions", "asset_refs"]
    for name in dict_or_list_fields:
        if name in data and data[name] is not None and not isinstance(data[name], (dict, list)):
            errors.append(f"{name} must be an object or list")

    dict_or_str_fields = ["camera", "lighting", "visual_style"]
    for name in dict_or_str_fields:
        if name in data and data[name] is not None and not isinstance(data[name], (dict, str)):
            errors.append(f"{name} must be an object or string")

    if "render_settings" in data and data["render_settings"] is not None:
        _expect_type(data["render_settings"], dict, "render_settings", errors)

    return errors
