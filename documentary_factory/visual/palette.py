"""Color and palette utilities.

All colors are represented as skia.Color4f for drawing, with helpers for hex
conversion, interpolation, and WCAG-style contrast checks.
"""

from __future__ import annotations

from dataclasses import dataclass

import skia


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def hex_color(value: str, alpha: float = 1.0) -> skia.Color4f:
    """Convert '#RRGGBB' or 'RRGGBB' to skia.Color4f."""
    v = value.lstrip("#")
    if len(v) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {value!r}")
    r = int(v[0:2], 16) / 255.0
    g = int(v[2:4], 16) / 255.0
    b = int(v[4:6], 16) / 255.0
    return skia.Color4f(r, g, b, clamp01(alpha))


def color_to_tuple(color: skia.Color4f) -> tuple[float, float, float, float]:
    return (float(color.fR), float(color.fG), float(color.fB), float(color.fA))


def lerp_color(a: skia.Color4f, b: skia.Color4f, t: float) -> skia.Color4f:
    """Linearly interpolate two colors; t is clamped to [0, 1]."""
    t = clamp01(t)
    return skia.Color4f(
        a.fR + (b.fR - a.fR) * t,
        a.fG + (b.fG - a.fG) * t,
        a.fB + (b.fB - a.fB) * t,
        a.fA + (b.fA - a.fA) * t,
    )


def _srgb_to_linear(c: float) -> float:
    c = clamp01(c)
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(color: skia.Color4f) -> float:
    r = _srgb_to_linear(color.fR)
    g = _srgb_to_linear(color.fG)
    b = _srgb_to_linear(color.fB)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: skia.Color4f, bg: skia.Color4f) -> float:
    """WCAG contrast ratio between two colors."""
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


@dataclass(frozen=True)
class Palette:
    """A small named palette used by backgrounds and characters."""

    name: str
    background: skia.Color4f
    surface: skia.Color4f
    primary: skia.Color4f
    secondary: skia.Color4f
    accent: skia.Color4f
    text: skia.Color4f
    muted: skia.Color4f

    @staticmethod
    def documentary() -> "Palette":
        return Palette(
            name="documentary",
            background=hex_color("#F4EFE6"),
            surface=hex_color("#FFF9F0"),
            primary=hex_color("#2B5C7A"),
            secondary=hex_color("#D97745"),
            accent=hex_color("#7AA095"),
            text=hex_color("#1F2933"),
            muted=hex_color("#667788"),
        )

    @staticmethod
    def midnight() -> "Palette":
        return Palette(
            name="midnight",
            background=hex_color("#101820"),
            surface=hex_color("#182430"),
            primary=hex_color("#4CC9F0"),
            secondary=hex_color("#F72585"),
            accent=hex_color("#B8F2E6"),
            text=hex_color("#F5F7FA"),
            muted=hex_color("#93A4B5"),
        )
