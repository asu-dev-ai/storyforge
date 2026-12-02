"""Core models and validation for the documentary factory."""

from .scene_spec import SceneSpec, ValidationError
from .project import Beat, Chapter, Project
from .validate import validate_scene, validate_project

__all__ = [
    "SceneSpec",
    "ValidationError",
    "Beat",
    "Chapter",
    "Project",
    "validate_scene",
    "validate_project",
]
