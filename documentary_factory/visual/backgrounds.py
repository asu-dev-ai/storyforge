"""Procedural background generators.

Each function draws a deterministic background onto a Canvas. Optional camera
and parallax parameters let callers add simple motion.
"""

from __future__ import annotations

import math

import skia

from .palette import Palette, hex_color, lerp_color
from .primitives import Canvas


def _sky_gradient(c: Canvas, top: skia.Color4f, bottom: skia.Color4f) -> None:
    # Simple banded gradient approximation to avoid skia shader version quirks.
    steps = max(2, c.height)
    for y in range(steps):
        t = y / max(1, steps - 1)
        color = lerp_color(top, bottom, t)
        c.line(0, y, c.width, y, color, stroke=1.5)


def draw_office(
    c: Canvas,
    t: float = 0.0,
    palette: Palette | None = None,
    camera_x: float = 0.0,
    camera_y: float = 0.0,
) -> None:
    pal = palette or Palette.documentary()
    c.clear(pal.background)
    # Wall
    c.rect(0, 0, c.width, int(c.height * 0.68), hex_color("#EFE7DA"))
    # Floor
    c.rect(0, int(c.height * 0.68), c.width, int(c.height * 0.32), hex_color("#D8C3A5"))
    c.line(0, int(c.height * 0.68), c.width, int(c.height * 0.68), hex_color("#B89B7A"), stroke=3)

    # Window with parallax
    wx = 760 - camera_x * 0.2
    wy = 90 - camera_y * 0.1
    c.round_rect(wx, wy, 340, 220, 12, hex_color("#CFE8F6"))
    c.round_rect(wx, wy, 340, 220, 12, hex_color("#7A8C99"), stroke=6)
    c.line(wx + 170, wy, wx + 170, wy + 220, hex_color("#7A8C99"), stroke=5)
    c.line(wx, wy + 110, wx + 340, wy + 110, hex_color("#7A8C99"), stroke=5)
    # Distant city through window
    for i, h in enumerate([60, 95, 75, 120, 85, 100, 70]):
        bx = wx + 20 + i * 45 - camera_x * 0.1
        c.rect(bx, wy + 220 - h, 34, h, hex_color("#9AB0C0", alpha=0.9))

    # Desk
    dx = 120 - camera_x * 0.5
    dy = 430 - camera_y * 0.2
    c.round_rect(dx, dy, 720, 34, 8, hex_color("#8B5A2B"))
    c.rect(dx + 40, dy + 34, 28, 140, hex_color("#704623"))
    c.rect(dx + 650, dy + 34, 28, 140, hex_color("#704623"))

    # Monitor
    c.round_rect(dx + 290, dy - 150, 180, 120, 8, hex_color("#243447"))
    c.rect(dx + 372, dy - 30, 16, 30, hex_color("#556677"))
    c.rect(dx + 345, dy, 70, 10, hex_color("#556677"))
    c.round_rect(dx + 300, dy - 140, 160, 100, 4, hex_color("#355C7D"))
    c.line(dx + 320, dy - 110, dx + 430, dy - 110, hex_color("#D8F3FF"), stroke=3)
    c.line(dx + 320, dy - 90, dx + 410, dy - 90, hex_color("#D8F3FF"), stroke=3)
    c.line(dx + 320, dy - 70, dx + 440, dy - 70, hex_color("#D8F3FF"), stroke=3)

    # Plant
    px = dx + 600
    py = dy - 60
    c.round_rect(px, py + 40, 50, 45, 8, hex_color("#D97745"))
    c.circle(px + 25, py + 20, 22, hex_color("#5E8B5A"))
    c.circle(px + 10, py + 30, 16, hex_color("#6FA36B"))
    c.circle(px + 40, py + 30, 16, hex_color("#4F7A4B"))

    # Clock
    c.circle(180 - camera_x * 0.15, 120, 34, hex_color("#FFF9F0"))
    c.circle(180 - camera_x * 0.15, 120, 34, hex_color("#7A8C99"), stroke=4)
    c.line(180 - camera_x * 0.15, 120, 180 - camera_x * 0.15, 98, hex_color("#333333"), stroke=3)
    c.line(180 - camera_x * 0.15, 120, 200 - camera_x * 0.15, 120, hex_color("#333333"), stroke=3)


def draw_city(
    c: Canvas,
    t: float = 0.0,
    palette: Palette | None = None,
    camera_x: float = 0.0,
    camera_y: float = 0.0,
) -> None:
    pal = palette or Palette.documentary()
    _sky_gradient(c, hex_color("#BEE3F8"), hex_color("#F7E7CE"))
    # Sun
    c.circle(1080 - camera_x * 0.05, 100 - camera_y * 0.05, 46, hex_color("#FFD166", alpha=0.95))

    # Far buildings
    for i in range(12):
        h = 140 + (i % 5) * 45
        x = i * 120 - 60 - camera_x * 0.15
        c.rect(x, c.height - 210 - h, 90, h, hex_color("#9FB3C8"))
    # Mid buildings
    for i in range(9):
        h = 170 + (i % 4) * 55
        x = i * 160 - 40 - camera_x * 0.35
        c.rect(x, c.height - 180 - h, 120, h, hex_color("#6C809A"))
        for wy in range(c.height - 180 - h + 20, c.height - 200, 34):
            for wx in range(int(x + 14), int(x + 104), 28):
                on = ((i * 7 + wy) % 3) != 0
                c.rect(wx, wy, 14, 18, hex_color("#FFF3BF" if on else "#DCE7F3", alpha=0.9))
    # Ground
    c.rect(0, c.height - 180, c.width, 180, hex_color("#7A7F87"))
    c.rect(0, c.height - 120, c.width, 60, hex_color("#60656D"))
    for i in range(10):
        lx = i * 160 - ((camera_x * 0.6) % 160)
        c.round_rect(lx, c.height - 95, 80, 10, 3, hex_color("#F4D35E"))


def draw_landscape(
    c: Canvas,
    t: float = 0.0,
    palette: Palette | None = None,
    camera_x: float = 0.0,
    camera_y: float = 0.0,
) -> None:
    pal = palette or Palette.documentary()
    _sky_gradient(c, hex_color("#8EC5FC"), hex_color("#E0F7FA"))
    # Clouds
    for i, (cx0, cy0, s) in enumerate([(180, 120, 1.0), (520, 90, 0.8), (860, 140, 1.2), (1120, 100, 0.7)]):
        cxp = cx0 - camera_x * 0.08 + math.sin(t * 0.2 + i) * 8
        c.circle(cxp, cy0, 28 * s, hex_color("#FFFFFF", alpha=0.9))
        c.circle(cxp + 28 * s, cy0 + 5 * s, 24 * s, hex_color("#FFFFFF", alpha=0.9))
        c.circle(cxp - 28 * s, cy0 + 8 * s, 22 * s, hex_color("#FFFFFF", alpha=0.9))
        c.rect(cxp - 45 * s, cy0, 90 * s, 24 * s, hex_color("#FFFFFF", alpha=0.9))

    # Hills
    hill_specs = [
        (hex_color("#7BAE7F"), 0.15, 340),
        (hex_color("#5E9462"), 0.3, 400),
        (hex_color("#487A4C"), 0.5, 470),
    ]
    for color, pf, base_y in hill_specs:
        y = base_y - camera_y * pf
        points = [(-100, c.height)]
        for x in range(-100, c.width + 140, 120):
            px = x - camera_x * pf
            py = y - 35 * math.sin((x + pf * 900) / 180.0)
            points.append((px, py))
        points.append((c.width + 140, c.height))
        c.polygon(points, color)

    # Ground
    c.rect(0, c.height - 110, c.width, 110, hex_color("#6B8E4E"))
    c.rect(0, c.height - 90, c.width, 90, hex_color("#7FA15E"))


def draw_infographic_background(
    c: Canvas,
    t: float = 0.0,
    palette: Palette | None = None,
    camera_x: float = 0.0,
    camera_y: float = 0.0,
) -> None:
    pal = palette or Palette.documentary()
    c.clear(pal.background)
    # Grid
    grid_color = hex_color("#D9D2C4", alpha=0.7)
    step = 64
    ox = -int(camera_x * 0.2) % step
    oy = -int(camera_y * 0.2) % step
    for x in range(ox - step, c.width + step, step):
        c.line(x, 0, x, c.height, grid_color, stroke=1)
    for y in range(oy - step, c.height + step, step):
        c.line(0, y, c.width, y, grid_color, stroke=1)

    # Accent blocks
    c.round_rect(60 - camera_x * 0.1, 60 - camera_y * 0.1, 220, 90, 16, hex_color("#FFFFFF", alpha=0.75))
    c.round_rect(980 - camera_x * 0.15, 520 - camera_y * 0.1, 240, 120, 20, hex_color("#FFFFFF", alpha=0.65))
    c.circle(1120 - camera_x * 0.08, 110, 80, hex_color("#7AA095", alpha=0.12))
    c.circle(160 - camera_x * 0.08, 590, 110, hex_color("#D97745", alpha=0.10))
