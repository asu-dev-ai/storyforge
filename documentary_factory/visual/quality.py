"""Basic frame quality checks using Pillow and numpy.

These checks are intentionally simple and model-free. They provide quick
heuristics for composition, contrast, and empty space.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any

import numpy as np
from PIL import Image, ImageFilter, ImageStat


@dataclass
class QualityReport:
    width: int
    height: int
    brightness: float
    contrast: float
    edge_density: float
    empty_space_ratio: float
    center_of_mass: tuple[float, float]
    third_rule_offset: float
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _to_pil(frame: Any) -> Image.Image:
    if isinstance(frame, Image.Image):
        return frame.convert("RGBA")
    if hasattr(frame, "to_numpy_rgba"):
        arr = frame.to_numpy_rgba()
        return Image.fromarray(arr, mode="RGBA")
    if isinstance(frame, np.ndarray):
        arr = frame
        if arr.ndim != 3 or arr.shape[2] not in (3, 4):
            raise ValueError("Expected HxWx3 or HxWx4 numpy array")
        if arr.shape[2] == 3:
            return Image.fromarray(arr.astype(np.uint8), mode="RGB").convert("RGBA")
        return Image.fromarray(arr.astype(np.uint8), mode="RGBA")
    raise TypeError(f"Unsupported frame type: {type(frame)!r}")


def analyze_frame(frame: Any, empty_edge_threshold: float = 12.0) -> QualityReport:
    """Run basic composition/contrast/empty-space checks.

    empty_edge_threshold: lower means more pixels count as "empty" (low detail).
    """
    img = _to_pil(frame)
    w, h = img.size
    gray = img.convert("L")
    arr = np.asarray(gray, dtype=np.float32)

    brightness = float(arr.mean() / 255.0)
    contrast = float(arr.std() / 255.0)

    # Edge density via simple gradient magnitude.
    gx = np.abs(np.diff(arr, axis=1))
    gy = np.abs(np.diff(arr, axis=0))
    # Align shapes
    grad = np.zeros_like(arr)
    grad[:, 1:] += gx
    grad[1:, :] += gy
    edge_density = float((grad > 30.0).mean())

    # Empty space: low local edge/detail areas.
    edges = gray.filter(ImageFilter.FIND_EDGES)
    edge_arr = np.asarray(edges, dtype=np.float32)
    empty_mask = edge_arr < float(empty_edge_threshold)
    empty_space_ratio = float(empty_mask.mean())

    # Center of mass from inverted luminance so darker/content areas count more.
    mass = 255.0 - arr
    total = float(mass.sum())
    if total <= 1e-6:
        com_x, com_y = 0.5, 0.5
    else:
        ys, xs = np.indices(arr.shape)
        com_x = float((xs * mass).sum() / total / max(1, w - 1))
        com_y = float((ys * mass).sum() / total / max(1, h - 1))

    # Rule of thirds: distance from nearest third intersection, normalized.
    thirds = [(1 / 3, 1 / 3), (2 / 3, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 2 / 3)]
    dists = [((com_x - tx) ** 2 + (com_y - ty) ** 2) ** 0.5 for tx, ty in thirds]
    third_rule_offset = float(min(dists))

    warnings: list[str] = []
    if contrast < 0.08:
        warnings.append("low_contrast")
    if brightness < 0.15:
        warnings.append("too_dark")
    if brightness > 0.92:
        warnings.append("too_bright")
    if empty_space_ratio > 0.72:
        warnings.append("large_empty_space")
    if edge_density < 0.01:
        warnings.append("low_detail")
    if third_rule_offset > 0.35:
        warnings.append("subject_off_center")

    return QualityReport(
        width=w,
        height=h,
        brightness=brightness,
        contrast=contrast,
        edge_density=edge_density,
        empty_space_ratio=empty_space_ratio,
        center_of_mass=(com_x, com_y),
        third_rule_offset=third_rule_offset,
        warnings=warnings,
    )
