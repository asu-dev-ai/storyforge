from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .project import validate_project_dict
from .scene_spec import ValidationError, validate_scene_dict


def validate_scene(data: Any) -> list[str]:
    """Return validation errors for a SceneSpec-like dict. Empty list means valid."""
    return validate_scene_dict(data)


def validate_project(data: Any) -> list[str]:
    """Return validation errors for a Project-like dict. Empty list means valid."""
    return validate_project_dict(data)


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as f:
        return json.load(f)


def validate_scene_file(path: str | Path) -> list[str]:
    try:
        data = load_json(path)
    except Exception as e:  # pragma: no cover - CLI surface
        return [f"failed to read/parse JSON: {e}"]
    return validate_scene(data)


def validate_project_file(path: str | Path) -> list[str]:
    try:
        data = load_json(path)
    except Exception as e:  # pragma: no cover - CLI surface
        return [f"failed to read/parse JSON: {e}"]
    # Accept either a full project or a single scene for convenience.
    if isinstance(data, dict) and "scene_id" in data and "project_id" not in data:
        return validate_scene(data)
    return validate_project(data)


def ensure_valid_scene(data: Any) -> None:
    errors = validate_scene(data)
    if errors:
        raise ValidationError("; ".join(errors))


def ensure_valid_project(data: Any) -> None:
    errors = validate_project(data)
    if errors:
        raise ValidationError("; ".join(errors))
