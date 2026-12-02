"""Simple animated infographic primitives."""

from __future__ import annotations

from dataclasses import dataclass

import skia

from .palette import Palette, hex_color
from .primitives import Canvas


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def animated_value(start: float, end: float, t: float) -> float:
    t = clamp01(t)
    return start + (end - start) * t


@dataclass
class BarChart:
    title: str
    labels: list[str]
    values: list[float]
    max_value: float | None = None
    bar_color: skia.Color4f | None = None
    text_color: skia.Color4f | None = None

    def draw(
        self,
        c: Canvas,
        x: float,
        y: float,
        w: float,
        h: float,
        progress: float = 1.0,
        palette: Palette | None = None,
    ) -> None:
        pal = palette or Palette.documentary()
        bar_color = self.bar_color or pal.primary
        text_color = self.text_color or pal.text
        muted = pal.muted
        progress = clamp01(progress)

        # Panel
        c.round_rect(x, y, w, h, 16, hex_color("#FFFFFF", alpha=0.88))
        c.round_rect(x, y, w, h, 16, hex_color("#CBD5E1"), stroke=2)
        c.text(self.title, x + 20, y + 36, text_color, size=28)

        if not self.values:
            return
        max_v = self.max_value if self.max_value is not None else max(1.0, max(self.values))
        chart_left = x + 60
        chart_right = x + w - 30
        chart_top = y + 70
        chart_bottom = y + h - 50
        chart_w = chart_right - chart_left
        chart_h = chart_bottom - chart_top

        # Axes/grid
        c.line(chart_left, chart_top, chart_left, chart_bottom, muted, stroke=2)
        c.line(chart_left, chart_bottom, chart_right, chart_bottom, muted, stroke=2)
        for i in range(1, 5):
            gy = chart_bottom - chart_h * i / 4
            c.line(chart_left, gy, chart_right, gy, hex_color("#D8DEE6"), stroke=1)

        n = len(self.values)
        gap = 18
        bar_w = (chart_w - gap * (n + 1)) / max(1, n)
        for i, (label, value) in enumerate(zip(self.labels, self.values)):
            v = max(0.0, float(value)) * progress
            bh = (v / max_v) * chart_h
            bx = chart_left + gap + i * (bar_w + gap)
            by = chart_bottom - bh
            c.round_rect(bx, by, bar_w, bh, 8, bar_color)
            c.text(label, bx + bar_w / 2, chart_bottom + 28, muted, size=20, align="center")
            c.text(f"{value * progress:.0f}", bx + bar_w / 2, by - 10, text_color, size=18, align="center")


@dataclass
class LabelBox:
    text: str
    color: skia.Color4f | None = None
    text_color: skia.Color4f | None = None

    def draw(self, c: Canvas, x: float, y: float, padding: float = 14, size: float = 24) -> None:
        color = self.color or hex_color("#FFFFFF", alpha=0.92)
        text_color = self.text_color or hex_color("#1F2933")
        # Rough width estimate for deterministic layout without font measurement dependency.
        est_w = max(80, len(self.text) * size * 0.56 + padding * 2)
        est_h = size + padding * 1.6
        c.round_rect(x, y, est_w, est_h, 10, color)
        c.round_rect(x, y, est_w, est_h, 10, hex_color("#CBD5E1"), stroke=2)
        c.text(self.text, x + padding, y + padding + size * 0.8, text_color, size=size)
