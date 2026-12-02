"""Camera, parallax, easing, and transition helpers."""

from __future__ import annotations

from dataclasses import dataclass

import skia

from .primitives import Canvas


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def lerp(a: float, b: float, t: float) -> float:
    t = clamp01(t)
    return a + (b - a) * t


def ease_in_out(t: float) -> float:
    t = clamp01(t)
    if t < 0.5:
        return 4 * t * t * t
    return 1 - (-2 * t + 2) ** 3 / 2


def ease_out_cubic(t: float) -> float:
    t = clamp01(t)
    return 1 - (1 - t) ** 3


@dataclass
class Camera:
    x: float = 0.0
    y: float = 0.0
    zoom: float = 1.0

    def transformed(self, t: float, start: "Camera | None" = None, ease=ease_in_out) -> "Camera":
        """Interpolate from start (or origin) to this camera at progress t."""
        s = start or Camera()
        p = ease(t)
        return Camera(
            x=lerp(s.x, self.x, p),
            y=lerp(s.y, self.y, p),
            zoom=lerp(s.zoom, self.zoom, p),
        )


def apply_camera(c: Canvas, cam: Camera, anchor_x: float | None = None, anchor_y: float | None = None) -> None:
    """Apply camera transform to canvas. Call inside save/restore."""
    ax = c.width / 2 if anchor_x is None else anchor_x
    ay = c.height / 2 if anchor_y is None else anchor_y
    c.translate(ax, ay)
    c.scale(cam.zoom, cam.zoom)
    c.translate(-ax - cam.x, -ay - cam.y)


def parallax_offset(camera_x: float, camera_y: float, depth: float) -> tuple[float, float]:
    """Compute parallax offset. depth 0=fixed, 1=moves with camera."""
    return (-camera_x * depth, -camera_y * depth)


def fade_alpha(t: float, fade_in: float = 0.0, fade_out: float = 0.0, duration: float = 1.0) -> float:
    """Return alpha for fade-in/out over duration."""
    if duration <= 0:
        return 1.0
    a = 1.0
    if fade_in > 0 and t < fade_in:
        a = min(a, clamp01(t / fade_in))
    if fade_out > 0 and t > duration - fade_out:
        a = min(a, clamp01((duration - t) / fade_out))
    return clamp01(a)


def slide_offset(t: float, start: float, end: float, duration: float, ease=ease_out_cubic) -> float:
    if duration <= 0:
        return end
    return lerp(start, end, ease(t / duration))
