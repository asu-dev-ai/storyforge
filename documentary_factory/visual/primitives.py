"""Skia drawing helpers.

The Canvas class wraps a raster skia.Surface and exposes simple deterministic
drawing operations. Coordinates are in pixels.
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import skia


class Canvas:
    def __init__(self, width: int, height: int, background: skia.Color4f | None = None):
        self.width = int(width)
        self.height = int(height)
        self.surface = skia.Surface(self.width, self.height)
        self.canvas = self.surface.getCanvas()
        if background is not None:
            self.clear(background)
        else:
            self.clear(skia.Color4f(1, 1, 1, 1))

    def clear(self, color: skia.Color4f) -> None:
        self.canvas.clear(color)

    def save(self) -> None:
        self.canvas.save()

    def restore(self) -> None:
        self.canvas.restore()

    def translate(self, x: float, y: float) -> None:
        self.canvas.translate(float(x), float(y))

    def rotate(self, degrees: float, cx: float = 0.0, cy: float = 0.0) -> None:
        self.canvas.rotate(float(degrees), float(cx), float(cy))

    def scale(self, sx: float, sy: float | None = None) -> None:
        if sy is None:
            sy = sx
        self.canvas.scale(float(sx), float(sy))

    def clip_rect(self, x: float, y: float, w: float, h: float) -> None:
        self.canvas.clipRect(skia.Rect.MakeXYWH(float(x), float(y), float(w), float(h)))

    @staticmethod
    def _paint(
        color: skia.Color4f,
        style: skia.Paint.kFill_Style | skia.Paint.kStroke_Style = skia.Paint.kFill_Style,
        stroke_width: float = 1.0,
        alpha: float | None = None,
    ) -> skia.Paint:
        c = skia.Color4f(color.fR, color.fG, color.fB, color.fA if alpha is None else float(alpha))
        paint = skia.Paint(Color=c, AntiAlias=True, Style=style, StrokeWidth=float(stroke_width))
        if style == skia.Paint.kStroke_Style:
            paint.setStrokeCap(skia.Paint.kRound_Cap)
            paint.setStrokeJoin(skia.Paint.kRound_Join)
        return paint

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: skia.Color4f,
        stroke: float = 0.0,
        alpha: float | None = None,
    ) -> None:
        style = skia.Paint.kStroke_Style if stroke > 0 else skia.Paint.kFill_Style
        paint = self._paint(color, style=style, stroke_width=max(1.0, stroke), alpha=alpha)
        self.canvas.drawRect(skia.Rect.MakeXYWH(float(x), float(y), float(w), float(h)), paint)

    def round_rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        radius: float,
        color: skia.Color4f,
        stroke: float = 0.0,
        alpha: float | None = None,
    ) -> None:
        style = skia.Paint.kStroke_Style if stroke > 0 else skia.Paint.kFill_Style
        paint = self._paint(color, style=style, stroke_width=max(1.0, stroke), alpha=alpha)
        rr = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(float(x), float(y), float(w), float(h)), float(radius), float(radius))
        self.canvas.drawRRect(rr, paint)

    def circle(
        self,
        cx: float,
        cy: float,
        r: float,
        color: skia.Color4f,
        stroke: float = 0.0,
        alpha: float | None = None,
    ) -> None:
        style = skia.Paint.kStroke_Style if stroke > 0 else skia.Paint.kFill_Style
        paint = self._paint(color, style=style, stroke_width=max(1.0, stroke), alpha=alpha)
        self.canvas.drawCircle(float(cx), float(cy), float(r), paint)

    def ellipse(
        self,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        color: skia.Color4f,
        stroke: float = 0.0,
        alpha: float | None = None,
    ) -> None:
        style = skia.Paint.kStroke_Style if stroke > 0 else skia.Paint.kFill_Style
        paint = self._paint(color, style=style, stroke_width=max(1.0, stroke), alpha=alpha)
        self.canvas.drawOval(skia.Rect.MakeXYWH(float(cx - rx), float(cy - ry), float(rx * 2), float(ry * 2)), paint)

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: skia.Color4f,
        stroke: float = 2.0,
        alpha: float | None = None,
    ) -> None:
        paint = self._paint(color, style=skia.Paint.kStroke_Style, stroke_width=float(stroke), alpha=alpha)
        self.canvas.drawLine(float(x1), float(y1), float(x2), float(y2), paint)

    def polygon(
        self,
        points: Sequence[tuple[float, float]],
        color: skia.Color4f,
        stroke: float = 0.0,
        alpha: float | None = None,
    ) -> None:
        if len(points) < 3:
            return
        path = skia.Path()
        path.moveTo(float(points[0][0]), float(points[0][1]))
        for x, y in points[1:]:
            path.lineTo(float(x), float(y))
        path.close()
        style = skia.Paint.kStroke_Style if stroke > 0 else skia.Paint.kFill_Style
        paint = self._paint(color, style=style, stroke_width=max(1.0, stroke), alpha=alpha)
        self.canvas.drawPath(path, paint)

    def text(
        self,
        text: str,
        x: float,
        y: float,
        color: skia.Color4f,
        size: float = 24,
        font_name: str | None = None,
        alpha: float | None = None,
        align: str = "left",
    ) -> skia.Rect:
        """Draw text. y is baseline. Returns measured bounds."""
        typeface = skia.Typeface(font_name) if font_name else None
        font = skia.Font(typeface, float(size))
        paint = self._paint(color, alpha=alpha)
        blob = skia.TextBlob(text, font)
        measured = font.measureText(text)
        if isinstance(measured, (tuple, list)):
            width = float(measured[1] if len(measured) > 1 else measured[0])
        else:
            width = float(measured)
        draw_x = float(x)
        if align == "center":
            draw_x -= width / 2.0
        elif align == "right":
            draw_x -= width
        self.canvas.drawTextBlob(blob, draw_x, float(y), paint)
        # Approximate bounds; height uses font metrics.
        metrics = font.getMetrics()
        top = float(y + metrics.fAscent)
        bottom = float(y + metrics.fDescent)
        return skia.Rect.MakeLTRB(draw_x, top, draw_x + width, bottom)

    def to_image(self) -> skia.Image:
        return self.surface.makeImageSnapshot()

    def to_png_bytes(self) -> bytes:
        image = self.to_image()
        try:
            data = image.encodeToData(skia.kPNG, 100)
        except TypeError:
            data = image.encodeToData(skia.kPNG)
        if data is None:
            raise RuntimeError("Failed to encode PNG")
        return bytes(data)

    def save_png(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(self.to_png_bytes())
        return p

    def to_numpy_rgba(self):
        """Return HxWx4 uint8 RGBA array."""
        import numpy as np

        image = self.to_image()
        arr = np.frombuffer(image.tobytes(), dtype=np.uint8).copy().reshape(self.height, self.width, 4)
        # Skia N32 is platform-dependent (BGRA on Windows). Convert to RGBA.
        if image.colorType() == skia.kBGRA_8888_ColorType:
            arr = arr[:, :, [2, 1, 0, 3]]
        elif image.colorType() != skia.kRGBA_8888_ColorType:
            # Fallback: read pixels explicitly as RGBA.
            info = skia.ImageInfo.Make(self.width, self.height, skia.kRGBA_8888_ColorType, skia.kUnpremul_AlphaType)
            buf = bytearray(self.width * self.height * 4)
            if not image.readPixels(info, buf, self.width * 4, 0, 0):
                raise RuntimeError("Failed to read pixels as RGBA")
            arr = np.frombuffer(buf, dtype=np.uint8).copy().reshape(self.height, self.width, 4)
        return arr
