"""Reusable procedural asset library.

Assets are deterministic draw functions. Each asset function accepts a Canvas
and a transform/placement arguments, so scenes can compose them freely. No
external assets or generative models are used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import math
import skia

from .backgrounds import draw_city, draw_infographic_background, draw_landscape, draw_office
from .palette import Palette, hex_color, lerp_color
from .primitives import Canvas


@dataclass(frozen=True)
class StylePreset:
    name: str
    palette: Palette
    outline: skia.Color4f = field(default_factory=lambda: hex_color("#1A1A1A"))
    surface: skia.Color4f = field(default_factory=lambda: hex_color("#FFFFFF", alpha=0.9))
    shadow: skia.Color4f = field(default_factory=lambda: hex_color("#000000", alpha=0.12))


STYLE_PRESETS: dict[str, StylePreset] = {
    "documentary": StylePreset("documentary", Palette.documentary()),
    "midnight": StylePreset(
        "midnight",
        Palette.midnight(),
        outline=hex_color("#E2E8F0"),
        surface=hex_color("#182430", alpha=0.92),
        shadow=hex_color("#000000", alpha=0.25),
    ),
    "warm": StylePreset(
        "warm",
        Palette(
            name="warm",
            background=hex_color("#FFF7ED"),
            surface=hex_color("#FFFBF5"),
            primary=hex_color("#C2410C"),
            secondary=hex_color("#0F766E"),
            accent=hex_color("#F59E0B"),
            text=hex_color("#3F1D0B"),
            muted=hex_color("#7C5A45"),
        ),
    ),
}


def get_style(name: str = "documentary") -> StylePreset:
    return STYLE_PRESETS.get(name, STYLE_PRESETS["documentary"])


# ---------------------------------------------------------------------------
# Props
# ---------------------------------------------------------------------------

def draw_prop_desk(c: Canvas, x: float, y: float, w: float = 260, h: float = 18, *, style: StylePreset | None = None) -> None:
    s = style or get_style()
    wood = hex_color("#8B5A2B")
    dark = hex_color("#704623")
    c.round_rect(x, y, w, h, 6, wood)
    c.round_rect(x, y, w, h, 6, s.outline, stroke=1.5)
    c.rect(x + w * 0.08, y + h, 18, 70, dark)
    c.rect(x + w * 0.84, y + h, 18, 70, dark)


def draw_prop_laptop(c: Canvas, x: float, y: float, scale: float = 1.0, *, style: StylePreset | None = None, screen_glow: bool = True) -> None:
    s = style or get_style()
    w, h = 120 * scale, 74 * scale
    base_h = 10 * scale
    # Screen
    c.round_rect(x, y, w, h, 6 * scale, hex_color("#243447"))
    c.round_rect(x, y, w, h, 6 * scale, s.outline, stroke=1.5)
    screen = hex_color("#355C7D") if screen_glow else hex_color("#1F2933")
    c.round_rect(x + 6 * scale, y + 6 * scale, w - 12 * scale, h - 12 * scale, 3 * scale, screen)
    c.line(x + 14 * scale, y + 24 * scale, x + w - 24 * scale, y + 24 * scale, hex_color("#D8F3FF", alpha=0.9), stroke=2)
    c.line(x + 14 * scale, y + 38 * scale, x + w - 36 * scale, y + 38 * scale, hex_color("#D8F3FF", alpha=0.7), stroke=2)
    # Base
    c.round_rect(x - 10 * scale, y + h, w + 20 * scale, base_h, 3 * scale, hex_color("#94A3B8"))
    c.round_rect(x - 10 * scale, y + h, w + 20 * scale, base_h, 3 * scale, s.outline, stroke=1.2)


def draw_prop_phone(c: Canvas, x: float, y: float, scale: float = 1.0, *, style: StylePreset | None = None) -> None:
    s = style or get_style()
    w, h = 34 * scale, 62 * scale
    c.round_rect(x, y, w, h, 8 * scale, hex_color("#1F2933"))
    c.round_rect(x, y, w, h, 8 * scale, s.outline, stroke=1.5)
    c.round_rect(x + 3 * scale, y + 5 * scale, w - 6 * scale, h - 10 * scale, 5 * scale, hex_color("#60A5FA", alpha=0.85))
    c.circle(x + w / 2, y + h - 5 * scale, 1.8 * scale, hex_color("#CBD5E1"))


def draw_prop_chart_board(c: Canvas, x: float, y: float, w: float = 180, h: float = 120, *, style: StylePreset | None = None, title: str = "Metrics") -> None:
    s = style or get_style()
    c.round_rect(x, y, w, h, 10, s.surface)
    c.round_rect(x, y, w, h, 10, s.outline, stroke=1.8)
    c.text(title, x + 12, y + 24, s.palette.text, size=18)
    # Tiny bars
    vals = [0.35, 0.6, 0.45, 0.8, 0.7]
    bw = (w - 40) / len(vals) - 6
    base = y + h - 18
    for i, v in enumerate(vals):
        bx = x + 20 + i * (bw + 6)
        bh = (h - 52) * v
        c.round_rect(bx, base - bh, bw, bh, 4, [s.palette.primary, s.palette.secondary, s.palette.accent, s.palette.primary, s.palette.secondary][i % 5])


def draw_prop_map_pin(c: Canvas, x: float, y: float, scale: float = 1.0, *, style: StylePreset | None = None, color: skia.Color4f | None = None) -> None:
    s = style or get_style()
    pin = color or s.palette.secondary
    r = 14 * scale
    c.circle(x, y, r, pin)
    c.circle(x, y, r, s.outline, stroke=2)
    c.polygon([(x - r * 0.75, y + r * 0.6), (x + r * 0.75, y + r * 0.6), (x, y + r * 2.2)], pin)
    c.line(x - r * 0.75, y + r * 0.6, x, y + r * 2.2, s.outline, stroke=2)
    c.line(x + r * 0.75, y + r * 0.6, x, y + r * 2.2, s.outline, stroke=2)
    c.circle(x, y, r * 0.38, hex_color("#FFFFFF", alpha=0.95))


def draw_prop_microphone(c: Canvas, x: float, y: float, scale: float = 1.0, *, style: StylePreset | None = None) -> None:
    s = style or get_style()
    c.round_rect(x - 10 * scale, y - 28 * scale, 20 * scale, 30 * scale, 10 * scale, hex_color("#475569"))
    c.round_rect(x - 10 * scale, y - 28 * scale, 20 * scale, 30 * scale, 10 * scale, s.outline, stroke=1.5)
    c.line(x, y + 2 * scale, x, y + 26 * scale, s.outline, stroke=3)
    c.line(x - 12 * scale, y + 26 * scale, x + 12 * scale, y + 26 * scale, s.outline, stroke=3)
    c.circle(x, y - 20 * scale, 3 * scale, hex_color("#CBD5E1"))


def draw_prop_document(c: Canvas, x: float, y: float, w: float = 70, h: float = 90, *, style: StylePreset | None = None, title: str = "DOC") -> None:
    s = style or get_style()
    fold = min(18, w * 0.28)
    c.round_rect(x, y, w, h, 4, hex_color("#FFFDF8"))
    c.round_rect(x, y, w, h, 4, s.outline, stroke=1.4)
    c.polygon([(x + w - fold, y), (x + w, y + fold), (x + w - fold, y + fold)], hex_color("#E2E8F0"))
    c.text(title, x + 10, y + 24, s.palette.primary, size=14)
    for i in range(4):
        yy = y + 38 + i * 11
        c.line(x + 10, yy, x + w - 12, yy, hex_color("#94A3B8"), stroke=1.5)


# ---------------------------------------------------------------------------
# Scene templates
# ---------------------------------------------------------------------------

def scene_office(c: Canvas, *, t: float = 0.0, camera_x: float = 0.0, camera_y: float = 0.0, style: StylePreset | None = None) -> None:
    s = style or get_style()
    draw_office(c, t=t, palette=s.palette, camera_x=camera_x, camera_y=camera_y)


def scene_city(c: Canvas, *, t: float = 0.0, camera_x: float = 0.0, camera_y: float = 0.0, style: StylePreset | None = None) -> None:
    s = style or get_style()
    draw_city(c, t=t, palette=s.palette, camera_x=camera_x, camera_y=camera_y)


def scene_landscape(c: Canvas, *, t: float = 0.0, camera_x: float = 0.0, camera_y: float = 0.0, style: StylePreset | None = None) -> None:
    s = style or get_style()
    draw_landscape(c, t=t, palette=s.palette, camera_x=camera_x, camera_y=camera_y)


def scene_infographic(c: Canvas, *, t: float = 0.0, camera_x: float = 0.0, camera_y: float = 0.0, style: StylePreset | None = None) -> None:
    s = style or get_style()
    draw_infographic_background(c, t=t, palette=s.palette, camera_x=camera_x, camera_y=camera_y)


# ---------------------------------------------------------------------------
# Registry / factory
# ---------------------------------------------------------------------------

PropFn = Callable[..., None]
SceneFn = Callable[..., None]


class AssetLibrary:
    """Simple registry for procedural props and scene templates."""

    def __init__(self) -> None:
        self.props: dict[str, PropFn] = {}
        self.scenes: dict[str, SceneFn] = {}
        self.styles = dict(STYLE_PRESETS)
        self._register_defaults()

    def _register_defaults(self) -> None:
        self.register_prop("desk", draw_prop_desk)
        self.register_prop("laptop", draw_prop_laptop)
        self.register_prop("phone", draw_prop_phone)
        self.register_prop("chart_board", draw_prop_chart_board)
        self.register_prop("map_pin", draw_prop_map_pin)
        self.register_prop("microphone", draw_prop_microphone)
        self.register_prop("document", draw_prop_document)
        self.register_scene("office", scene_office)
        self.register_scene("city", scene_city)
        self.register_scene("landscape", scene_landscape)
        self.register_scene("infographic", scene_infographic)

    def register_prop(self, name: str, fn: PropFn) -> None:
        self.props[name] = fn

    def register_scene(self, name: str, fn: SceneFn) -> None:
        self.scenes[name] = fn

    def draw_prop(self, name: str, c: Canvas, *args, **kwargs) -> None:
        fn = self.props.get(name)
        if fn is None:
            raise KeyError(f"Unknown prop: {name}. Available: {sorted(self.props)}")
        fn(c, *args, **kwargs)

    def draw_scene(self, name: str, c: Canvas, **kwargs) -> None:
        fn = self.scenes.get(name)
        if fn is None:
            raise KeyError(f"Unknown scene: {name}. Available: {sorted(self.scenes)}")
        fn(c, **kwargs)

    def get_style(self, name: str = "documentary") -> StylePreset:
        return self.styles.get(name, self.styles["documentary"])


DEFAULT_ASSET_LIBRARY = AssetLibrary()


def get_default_asset_library() -> AssetLibrary:
    return DEFAULT_ASSET_LIBRARY
