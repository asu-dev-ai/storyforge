"""Integration bridge for rendering documentary_factory projects with model-free visuals.

``render_project`` is imported lazily (PEP 562) so lightweight tools in this package
(for example ``plan_to_project``) can run without Skia/ffmpeg installed.
"""

from __future__ import annotations

from typing import Any

__all__ = ["render_project"]


def __getattr__(name: str) -> Any:
    if name == "render_project":
        from .render_project import render_project

        return render_project
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
