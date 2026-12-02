"""
storyforge puppet_engine.py — flat-ink-line 2D animation renderer.

Fresh code, not forked. Produces: round-head puppet characters with one
uniform thick ink outline, moody night-lit sets with punched light pools
over a multiply-darkened scene, bloom pass, snappy overshoot animation,
handwritten labels, chapter cards, polaroid endings.

All per-video style parameters live in a Theme dataclass loaded from a
`style_profile.json`. Change profiles to change the look — the baked
default profile ships in ../profiles/paperbillions.json, and
extract_style.py can write new profiles by analysing a reference video.

Modes:
    python3 puppet_engine.py stills t1,t2,...
    python3 puppet_engine.py shot <name> <start_s> <end_s> <out.mp4>
    python3 puppet_engine.py probe       (prints theme + character cast)
"""
from __future__ import annotations
import os
import sys
import json
import math
import subprocess
from dataclasses import dataclass, field, asdict
from typing import Optional, Sequence

import numpy as np
import skia
import soundfile as sf


# ═══════════════════════════════════════════════════════════════════════════
# THEME — loaded from a style profile JSON, controls every visual parameter
# ═══════════════════════════════════════════════════════════════════════════

RES_W, RES_H = 1920, 1080
FPS = 30

_FONT_FALLBACKS = {
    "CaveatBrush-Regular.ttf": "LiberationSerif-Bold.ttf",
    "Kalam-Bold.ttf": "LiberationSans-Bold.ttf",
    "PermanentMarker-Regular.ttf": "LiberationSans-Bold.ttf",
}


def _find_font(filename: str) -> str:
    """Hunt for a font file across common locations; fall back if missing."""
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(here, "..", "fonts", filename),
        os.path.join(here, "fonts", filename),
        os.path.expanduser(f"~/vid/fonts/{filename}"),
        os.path.expanduser(f"~/.local/share/fonts/{filename}"),
        f"/usr/share/fonts/truetype/{filename.lower().split('-')[0]}/{filename}",
        f"/usr/share/fonts/truetype/freefont/{filename}",
        f"/usr/share/fonts/truetype/liberation/{filename}",
        os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", filename),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    # fallback
    fallback = _FONT_FALLBACKS.get(filename)
    win_fallbacks = {
        "CaveatBrush-Regular.ttf": ["arialbd.ttf", "segoeuib.ttf", "georgiab.ttf"],
        "Kalam-Bold.ttf": ["arialbd.ttf", "segoeuib.ttf", "calibrib.ttf"],
        "PermanentMarker-Regular.ttf": ["arialbd.ttf", "impact.ttf", "segoeuib.ttf"],
    }
    if fallback:
        for root in ("/usr/share/fonts/truetype/liberation",
                     "/usr/share/fonts/truetype/freefont",
                     os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")):
            p = os.path.join(root, fallback)
            if os.path.exists(p):
                return p
    for wf in win_fallbacks.get(filename, []):
        p = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", wf)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(f"Could not find font {filename} anywhere.")


@dataclass
class Theme:
    """All visual parameters for one style of video. Loaded from JSON profile."""
    # Palette (RGB tuples, converted on demand)
    ink: tuple = (24, 22, 27)
    ink_width: float = 6.0
    accent_red: str = '#C8242C'
    accent_gold: str = '#F2C14E'
    accent_lime: str = '#B8F04A'
    accent_cream: str = '#FFF6DC'

    # Lighting
    ambient_night: str = '#4A5A9A'       # multiply colour for night
    bloom_strength: float = 0.42
    bloom_blur_sigma: float = 20.0
    vignette_strength: float = 0.64
    vignette_inner: float = 0.42
    grade_saturation: float = 0.94
    grade_contrast: float = 0.97
    grade_lift: float = 0.012

    # Character proportions
    head_radius: float = 100.0
    body_top: float = -345.0
    body_bottom: float = -128.0
    body_width: float = 84.0
    body_corner: float = 66.0
    shoulder_offset_x: float = -56.0
    shoulder_offset_y: float = 54.0   # from body_top
    head_offset_y: float = -74.0      # from body_top
    stroke_character_min: float = 5.2
    stroke_character_scale: float = 4.0

    # Animation feel
    snap_strength: float = 1.9        # higher = snappier overshoot
    pop_peak: float = 1.15            # scale at peak of pop-in
    idle_bob_amplitude: float = 3.0
    blink_period: float = 2.7
    mouth_hold_frames: int = 3

    # Fonts
    font_hand: str = 'CaveatBrush-Regular.ttf'
    font_label: str = 'Kalam-Bold.ttf'
    font_marker: str = 'PermanentMarker-Regular.ttf'

    # Scene defaults
    camera_push_default: float = 0.07  # zoom from 1.0 to 1.07 across a shot
    whip_blur_sigma: float = 34.0

    def resolve_fonts(self):
        """Replace font filenames with absolute paths. Call once after load."""
        self._font_hand_path = _find_font(self.font_hand)
        self._font_label_path = _find_font(self.font_label)
        self._font_marker_path = _find_font(self.font_marker)
        self._typeface_hand = skia.Typeface.MakeFromFile(self._font_hand_path)
        self._typeface_label = skia.Typeface.MakeFromFile(self._font_label_path)
        self._typeface_marker = skia.Typeface.MakeFromFile(self._font_marker_path)

    def typeface(self, name: str) -> skia.Typeface:
        return {
            'hand': self._typeface_hand,
            'label': self._typeface_label,
            'marker': self._typeface_marker,
        }[name]


# One module-global theme. Rebuilt by load_theme(profile_path).
THEME: Theme = Theme()
THEME.resolve_fonts()


def load_theme(profile_path: Optional[str]):
    """Merge a style profile JSON into the module THEME."""
    global THEME
    base = asdict(Theme())
    if profile_path and os.path.exists(profile_path):
        overrides = json.load(open(profile_path))
        # only accept keys that exist on Theme
        allowed = set(base.keys())
        for k, v in overrides.items():
            if k in allowed:
                base[k] = v
            else:
                print(f"WARN: style profile key '{k}' is not a Theme field",
                      file=sys.stderr)
    THEME = Theme(**base)
    THEME.resolve_fonts()


# ═══════════════════════════════════════════════════════════════════════════
# Easing + math helpers (fresh names, not the aivxer ones)
# ═══════════════════════════════════════════════════════════════════════════

def clamp01(x: float) -> float:
    return 0.0 if x <= 0 else 1.0 if x >= 1 else x


def cosine_ease(t: float) -> float:
    """Smooth S-curve between 0 and 1."""
    t = clamp01(t)
    return 0.5 - 0.5 * math.cos(math.pi * t)


def cubic_out(t: float) -> float:
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def snap_overshoot(t: float, strength: Optional[float] = None) -> float:
    """Back-out ease — overshoots past 1 then settles. The 'snap and settle' feel."""
    k = strength if strength is not None else THEME.snap_strength
    t = clamp01(t) - 1
    return 1 + (k + 1) * t ** 3 + k * t ** 2


def pop_in(t: float, peak: Optional[float] = None) -> float:
    """0 -> peak -> 1 bounce used for labels, stamps, UI pop-ons."""
    p = peak if peak is not None else THEME.pop_peak
    if t <= 0: return 0.0
    if t >= 1: return 1.0
    if t < 0.6:
        return p * cubic_out(t / 0.6)
    return p - (p - 1) * cosine_ease((t - 0.6) / 0.4)


def lerp(a: float, b: float, k: float) -> float:
    return a + (b - a) * k


def frame_k(t: float, t0: float, dur: float) -> float:
    """Normalize 'time t, starting t0, duration dur' into 0..1."""
    return clamp01((t - t0) / max(dur, 1e-6))


def blink_now(t: float, period: Optional[float] = None,
              phase: float = 0.0) -> bool:
    p = period if period is not None else THEME.blink_period
    return ((t + phase) % p) < 0.1


# ═══════════════════════════════════════════════════════════════════════════
# Skia colour + paint helpers (small wrappers, not in aivxer's style)
# ═══════════════════════════════════════════════════════════════════════════

def rgb(triple, a: int = 255) -> int:
    return skia.Color(int(triple[0]), int(triple[1]), int(triple[2]), int(a))


def hx(h: str, a: int = 255) -> int:
    h = h.lstrip('#')
    return rgb((int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)), a)


def color_of(v, a: int = 255) -> int:
    return hx(v, a) if isinstance(v, str) else rgb(v, a)


def paint(v=None, a: int = 255, blur: float = 0,
          blend: Optional[int] = None) -> skia.Paint:
    p = skia.Paint(AntiAlias=True)
    if v is not None:
        p.setColor(color_of(v, a))
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if blend is not None:
        p.setBlendMode(blend)
    return p


def shader_paint(shader, blend: Optional[int] = None,
                 blur: float = 0) -> skia.Paint:
    p = skia.Paint(AntiAlias=True)
    p.setShader(shader)
    if blend is not None:
        p.setBlendMode(blend)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


def stroke_paint(w: Optional[float] = None, v=None, a: int = 255) -> skia.Paint:
    p = skia.Paint(AntiAlias=True)
    p.setColor(color_of(v if v is not None else THEME.ink, a))
    p.setStyle(skia.Paint.kStroke_Style)
    p.setStrokeWidth(w if w is not None else THEME.ink_width)
    p.setStrokeCap(skia.Paint.kRound_Cap)
    p.setStrokeJoin(skia.Paint.kRound_Join)
    return p


def gradient_radial(cx, cy, r, colors, stops=None):
    return skia.GradientShader.MakeRadial(
        center=(cx, cy), radius=r, colors=colors, positions=stops)


def gradient_linear(p0, p1, colors, stops=None):
    return skia.GradientShader.MakeLinear(
        points=[p0, p1], colors=colors, positions=stops)


# ═══════════════════════════════════════════════════════════════════════════
# Shape helpers — stroke follows fill, uniform ink
# ═══════════════════════════════════════════════════════════════════════════

def fill_then_outline(canvas, path, fill, line_w: Optional[float] = None,
                      ink_v=None):
    """Draw a path with a fill then a uniform ink outline on top."""
    canvas.drawPath(path, fill if isinstance(fill, skia.Paint) else paint(fill))
    if line_w != 0:
        canvas.drawPath(path, stroke_paint(line_w, ink_v))


def draw_rrect(canvas, x0, y0, x1, y1, fill, line_w: Optional[float] = None,
               radius: float = 0, ink_v=None):
    p = skia.Path()
    if radius:
        p.addRRect(skia.RRect.MakeRectXY(skia.Rect(x0, y0, x1, y1),
                                          radius, radius))
    else:
        p.addRect(skia.Rect(x0, y0, x1, y1))
    fill_then_outline(canvas, p, fill, line_w, ink_v)
    return p


def draw_circle(canvas, x, y, r, fill, line_w: Optional[float] = None,
                ink_v=None):
    p = skia.Path()
    p.addCircle(x, y, r)
    fill_then_outline(canvas, p, fill, line_w, ink_v)
    return p


def draw_oval(canvas, x0, y0, x1, y1, fill,
              line_w: Optional[float] = None, ink_v=None):
    p = skia.Path()
    p.addOval(skia.Rect(x0, y0, x1, y1))
    fill_then_outline(canvas, p, fill, line_w, ink_v)
    return p


def draw_line(canvas, x0, y0, x1, y1, w: Optional[float] = None,
              v=None, a: int = 255):
    canvas.drawLine(x0, y0, x1, y1, stroke_paint(w, v, a))


def draw_poly(canvas, points, fill, line_w: Optional[float] = None,
              ink_v=None, close: bool = True):
    p = skia.Path()
    p.moveTo(*points[0])
    for q in points[1:]:
        p.lineTo(*q)
    if close:
        p.close()
    fill_then_outline(canvas, p, fill, line_w, ink_v)
    return p


# ═══════════════════════════════════════════════════════════════════════════
# Text — handwritten labels, chapter cards, lower thirds
# ═══════════════════════════════════════════════════════════════════════════

def text_width(s: str, size: float, font_name: str = 'label') -> float:
    return skia.Font(THEME.typeface(font_name), size).measureText(s)


def draw_label(canvas, s: str, x: float, y: float, size: float, color,
               font_name: str = 'label', align: str = 'left',
               stroke_w: float = 0, stroke_color=None,
               skew: float = -0.16, alpha: float = 1.0, rot: float = 0.0):
    """Hand-lettered label with optional ink stroke underneath for a sticker look."""
    font = skia.Font(THEME.typeface(font_name), size)
    w = font.measureText(s)
    ox = -w / 2 if align == 'center' else -w if align == 'right' else 0
    canvas.save()
    canvas.translate(x, y)
    if rot:
        canvas.rotate(rot)
    if skew:
        canvas.skew(skew, 0)
    if stroke_w:
        sc = stroke_color if stroke_color is not None else THEME.ink
        canvas.drawString(s, ox, 0, font,
                          stroke_paint(stroke_w, sc, int(255 * alpha)))
    canvas.drawString(s, ox, 0, font, paint(color, int(255 * alpha)))
    canvas.restore()
    return w


def render_chapter_card(canvas, title: str, progress: float,
                        size: float = 150):
    """Full-screen black card with the title typed on word-by-word."""
    canvas.drawRect(skia.Rect(0, 0, RES_W, RES_H), paint((0, 0, 0)))
    if not title:
        return
    n_chars = int(len(title) * clamp01(progress * 1.4))
    visible = title[:n_chars]
    if n_chars < len(title) and int(progress * 20) % 2 == 0:
        visible += "_"
    draw_label(canvas, visible, RES_W / 2, RES_H / 2 + size / 3, size,
               '#FFFFFF', font_name='hand', align='center',
               skew=-0.08, alpha=1.0)


def render_lower_third(canvas, name: str, subtitle: str,
                       x: float, y: float, progress: float):
    """Dark box with a gold left bar — character's name typed on."""
    if progress <= 0:
        return
    k = snap_overshoot(clamp01(progress))
    w_total = 520 * k
    h_total = 110 * k
    canvas.save()
    canvas.translate(x, y)
    canvas.scale(k, k)
    # dark box
    draw_rrect(canvas, 0, 0, 520, 110, (20, 20, 24), line_w=4, radius=10)
    # gold bar
    canvas.drawRect(skia.Rect(0, 0, 14, 110), paint(THEME.accent_gold))
    # name
    draw_label(canvas, name, 36, 60, 56, '#F4F1E6',
               font_name='label', align='left', alpha=1.0)
    # subtitle
    draw_label(canvas, subtitle, 36, 94, 32, THEME.accent_gold,
               font_name='label', align='left', alpha=1.0)
    canvas.restore()


# ═══════════════════════════════════════════════════════════════════════════
# Lighting system — multiply-dark + punched holes + bloom + vignette
# ═══════════════════════════════════════════════════════════════════════════

def apply_night_pass(canvas, lights: list, ambient: Optional[str] = None):
    """Multiply a navy darkness over everything drawn so far,
    with soft holes where lights are.

    lights entries:
      ('pool', x, y, radius, alpha)        - round warm light
      ('oval', x, y, rx, ry, alpha)        - elongated light (lamp cone footprint)
      ('path', skia.Path, alpha, blur)     - arbitrary punched light shape
    """
    amb = ambient if ambient is not None else THEME.ambient_night
    p = skia.Paint()
    p.setBlendMode(skia.BlendMode.kMultiply)
    canvas.saveLayer(None, p)
    canvas.drawPaint(paint(amb))
    for L in lights:
        if L[0] == 'pool':
            _, x, y, r, a = L
            canvas.drawCircle(x, y, r, shader_paint(
                gradient_radial(x, y, r,
                                [rgb((0, 0, 0), int(255 * a)),
                                 rgb((0, 0, 0), int(255 * a * 0.75)),
                                 rgb((0, 0, 0), 0)],
                                [0, 0.5, 1]),
                blend=skia.BlendMode.kDstOut))
        elif L[0] == 'oval':
            _, x, y, rx, ry, a = L
            canvas.save()
            canvas.translate(x, y)
            canvas.scale(1, ry / rx)
            canvas.drawCircle(0, 0, rx, shader_paint(
                gradient_radial(0, 0, rx,
                                [rgb((0, 0, 0), int(255 * a)),
                                 rgb((0, 0, 0), int(255 * a * 0.7)),
                                 rgb((0, 0, 0), 0)],
                                [0, 0.55, 1]),
                blend=skia.BlendMode.kDstOut))
            canvas.restore()
        elif L[0] == 'path':
            _, path_, a, blur_sigma = L
            canvas.drawPath(path_, paint((0, 0, 0), int(255 * a),
                                          blur=blur_sigma,
                                          blend=skia.BlendMode.kDstOut))
    canvas.restore()


def add_glow_point(canvas, x: float, y: float, r: float, color,
                   alpha: float = 1.0):
    """Additive warm glow on top — for visible lamp bulbs and highlights."""
    canvas.drawCircle(x, y, r, shader_paint(
        gradient_radial(x, y, r,
                        [color_of(color, int(255 * alpha)),
                         color_of(color, int(255 * alpha * 0.4)),
                         color_of(color, 0)],
                        [0, 0.5, 1]),
        blend=skia.BlendMode.kPlus))


def build_cone_path(x: float, y: float, top_w: float, bot_w: float,
                    length: float, lean: float = 0) -> skia.Path:
    """Vertical cone (spotlight footprint) with optional horizontal lean."""
    p = skia.Path()
    p.moveTo(x - top_w / 2, y)
    p.lineTo(x + top_w / 2, y)
    p.lineTo(x + lean + bot_w / 2, y + length)
    p.lineTo(x + lean - bot_w / 2, y + length)
    p.close()
    return p


def begin_depth_blur(canvas, sigma: float):
    """Start a blur layer. Call canvas.restore() to end it."""
    p = skia.Paint()
    p.setImageFilter(skia.ImageFilters.Blur(sigma, sigma))
    canvas.saveLayer(None, p)


def draw_vignette(canvas, strength: Optional[float] = None,
                  inner: Optional[float] = None):
    s = strength if strength is not None else THEME.vignette_strength
    inn = inner if inner is not None else THEME.vignette_inner
    canvas.drawRect(skia.Rect(0, 0, RES_W, RES_H), shader_paint(
        gradient_radial(RES_W / 2, RES_H / 2, RES_W * 0.74,
                        [rgb((0, 0, 0), 0),
                         rgb((0, 0, 0), 0),
                         rgb((2, 3, 12), int(255 * s))],
                        [0, inn, 1])))


def _grade_matrix(s: float, contrast: float, lift: float) -> list[float]:
    lr, lg, lb = 0.2126, 0.7152, 0.0722
    m = [lr * (1 - s) + s, lg * (1 - s), lb * (1 - s),
         lr * (1 - s), lg * (1 - s) + s, lb * (1 - s),
         lr * (1 - s), lg * (1 - s), lb * (1 - s) + s]
    out = []
    for r in range(3):
        out += [m[r * 3 + i] * contrast for i in range(3)] + [0, lift]
    return out + [0, 0, 0, 1, 0]


def finish_frame(surface, bloom: Optional[float] = None,
                 blur_sigma: Optional[float] = None):
    """Colour grade the frame, then add a bloom pass. Call after all drawing."""
    bl = bloom if bloom is not None else THEME.bloom_strength
    bs = blur_sigma if blur_sigma is not None else THEME.bloom_blur_sigma
    canvas = surface.getCanvas()
    img = surface.makeImageSnapshot()
    canvas.clear(rgb((0, 0, 0)))
    grade_cf = skia.ColorFilters.Matrix(_grade_matrix(
        THEME.grade_saturation, THEME.grade_contrast, THEME.grade_lift))
    p = skia.Paint()
    p.setColorFilter(grade_cf)
    canvas.drawImage(img, 0, 0, skia.SamplingOptions(), p)
    if bl > 0:
        thresh = skia.ColorFilters.Matrix(
            [1.7, 0, 0, 0, -0.78,
             0, 1.7, 0, 0, -0.78,
             0, 0, 1.7, 0, -0.78,
             0, 0, 0, 1, 0])
        b = skia.Paint()
        b.setImageFilter(skia.ImageFilters.Blur(
            bs, bs, skia.TileMode.kClamp,
            skia.ImageFilters.ColorFilter(thresh)))
        b.setBlendMode(skia.BlendMode.kScreen)
        b.setAlphaf(bl)
        canvas.drawImage(img, 0, 0, skia.SamplingOptions(), b)


# ═══════════════════════════════════════════════════════════════════════════
# Puppet character — fresh dataclass-driven rig
# ═══════════════════════════════════════════════════════════════════════════

ARM_POSES = {
    # Each pose: (elbow_xy, hand_xy, show_hand)
    'down':     ((-90, -235), (-96, -168), True),
    'pocket':   ((-96, -232), (-70, -176), False),
    'hip':      ((-128, -238), (-84, -190), True),
    'present':  ((-128, -306), (-208, -338), True),
    'gesture':  ((-136, -262), (-152, -352), True),
    'chin':     ((-128, -262), (-62, -322), True),
    'hat':      ((-140, -400), (-104, -482), True),
    'hold':     ((-96, -236), (-44, -214), True),
    'push':     ((-120, -270), (-190, -262), True),
    'behind':   ((-70, -220), (-30, -200), False),
}


@dataclass
class Puppet:
    """One character's visual spec. Everything the renderer needs."""
    name: str = 'Unnamed'
    skin: str = '#E6BE8E'
    skin_shade: str = '#C99F70'
    outfit: str = '#3B4660'
    outfit_shade: str = '#2B3348'
    shirt: str = '#F4EFE2'
    tie: str = '#A8232B'
    hair: Optional[str] = None       # 'slick', 'bald', None
    hair_color: str = '#1C1B22'
    moustache: bool = False
    glasses: bool = False
    hat: bool = False
    hat_color: str = '#2E2E38'
    hat_band: str = '#7E1C24'
    bowtie: bool = False
    hanky: Optional[str] = None       # fill colour or None


def _blend_arm_pose(spec):
    """Resolve an arm spec to (elbow, hand, show_hand). Accepts a string or
    a (from, to, k) blend tuple for in-between frames."""
    if isinstance(spec, str):
        return ARM_POSES[spec]
    frm, to, k = spec
    k = snap_overshoot(k, strength=1.6)
    ea, ha, sa = ARM_POSES[frm]
    eb, hb, sb = ARM_POSES[to]
    return ((lerp(ea[0], eb[0], k), lerp(ea[1], eb[1], k)),
            (lerp(ha[0], hb[0], k), lerp(ha[1], hb[1], k)),
            (sb if k > 0.5 else sa))


def render_puppet(canvas, puppet: Puppet, feet_x: float, feet_y: float,
                  scale: float = 1.0, face: float = 0.0,
                  eyes: str = 'dot', mouth: str = 'smile',
                  brow: float = 0.0, brow_tilt: float = 0.0,
                  arm_left='down', arm_right='down',
                  tilt: float = 0.0, bob: float = 0.0, squash: float = 0.0,
                  sweat: float = -1.0, light_dir: int = -1,
                  rim: Optional[str] = None, sparkle: float = 0.0,
                  legs: Optional[list] = None):
    """Draw one puppet. feet_x,feet_y = bottom-centre at s=1.
    face: -1..1 (-1 profile left, 0 straight on, +1 profile right).
    light_dir: -1 key from left, +1 from right.
    """
    lw = max(THEME.stroke_character_min, THEME.stroke_character_scale / scale)
    R = THEME.head_radius
    BT = THEME.body_top
    BB = THEME.body_bottom
    BW = THEME.body_width
    HC_Y = BT + THEME.head_offset_y
    SH_X = THEME.shoulder_offset_x
    SH_Y = BT + THEME.shoulder_offset_y

    canvas.save()
    canvas.translate(feet_x, feet_y)
    canvas.scale(scale, scale)

    # legs
    if legs is None:
        legs = [(-24, 0, 0), (24, 0, 0)]
    for (hx0, fx, lift) in legs:
        canvas.drawLine(hx0, BB - 8, hx0 + fx, -lift, stroke_paint(lw))

    # squash + bob affect body / head only, not legs
    canvas.translate(0, -bob)
    canvas.scale(1 + squash * 0.6, 1 - squash)

    # ---- body (pill)
    body = skia.Path()
    body.addRRect(skia.RRect.MakeRectXY(
        skia.Rect(-BW, BT, BW, BB),
        THEME.body_corner, THEME.body_corner + 6))
    canvas.drawPath(body, paint(puppet.outfit))
    # shadow side
    canvas.save()
    canvas.clipPath(body, doAntiAlias=True)
    sh = skia.Path(body)
    sh.offset(light_dir * 16, -5)
    canvas.drawPath(
        skia.Op(body, sh, skia.PathOp.kDifference_PathOp),
        paint(puppet.outfit_shade))
    # shirt V
    v = skia.Path()
    v.moveTo(-34, BT - 4); v.lineTo(0, BT + 96); v.lineTo(34, BT - 4)
    v.close()
    canvas.drawPath(v, paint(puppet.shirt))
    # tie or bowtie
    if puppet.bowtie:
        by = BT + 40
        bt = skia.Path()
        bt.moveTo(0, by); bt.lineTo(-24, by - 14); bt.lineTo(-24, by + 14)
        bt.close()
        bt.moveTo(0, by); bt.lineTo(24, by - 14); bt.lineTo(24, by + 14)
        bt.close()
        fill_then_outline(canvas, bt, puppet.tie, lw * 0.75)
        draw_circle(canvas, 0, by, 5, puppet.tie, lw * 0.7)
    else:
        t = skia.Path()
        t.moveTo(-9, BT + 24); t.lineTo(9, BT + 24)
        t.lineTo(13, BT + 82); t.lineTo(0, BT + 98); t.lineTo(-13, BT + 82)
        t.close()
        fill_then_outline(canvas, t, puppet.tie, lw * 0.75)
    # lapels
    for sx in (-1, 1):
        lp = skia.Path()
        lp.moveTo(sx * 36, BT - 2); lp.lineTo(sx * 2, BT + 98)
        lp.lineTo(sx * 2, BB)
        canvas.drawPath(lp, stroke_paint(lw * 0.75))
        canvas.drawLine(sx * 22, BT + 58, sx * 40, BT + 44,
                        stroke_paint(lw * 0.6))
    # pocket hanky
    if puppet.hanky:
        draw_poly(canvas,
                  [(30, BT + 96), (52, BT + 92),
                   (48, BT + 76), (40, BT + 86), (33, BT + 76)],
                  puppet.hanky, lw * 0.55)
    canvas.restore()
    canvas.drawPath(body, stroke_paint(lw))

    # arms + hands
    for side, pose in ((-1, arm_left), (1, arm_right)):
        e, h, show = _blend_arm_pose(pose)
        m = 1 if side < 0 else -1
        sx, sy = SH_X * m, SH_Y
        ex, ey = e[0] * m, e[1]
        hx_, hy_ = h[0] * m, h[1]
        ap = skia.Path()
        ap.moveTo(sx, sy)
        ap.quadTo(1.35 * ex - 0.175 * (sx + hx_),
                  1.35 * ey - 0.175 * (sy + hy_), hx_, hy_)
        canvas.drawPath(ap, stroke_paint(lw))
        if show:
            draw_circle(canvas, hx_, hy_, 13, puppet.skin, lw * 0.8)

    # ---- head
    canvas.save()
    canvas.translate(0, HC_Y)
    canvas.rotate(tilt)

    # bald tufts behind the head
    if puppet.hair == 'bald':
        for sx in (-1, 1):
            tf = skia.Path()
            tf.moveTo(sx * 84, -44)
            for px, py in ((112, -34), (98, -18), (118, -4),
                           (100, 10), (112, 26), (86, 34)):
                tf.lineTo(sx * px, py)
            tf.close()
            fill_then_outline(canvas, tf, puppet.hair_color, lw * 0.8)

    head = skia.Path()
    head.addCircle(0, 0, R)
    canvas.drawPath(head, paint(puppet.skin))

    # face shadow (crescent)
    canvas.save()
    canvas.clipPath(head, doAntiAlias=True)
    lit = skia.Path(head)
    lit.offset(light_dir * 7, -17)
    canvas.drawPath(
        skia.Op(head, lit, skia.PathOp.kDifference_PathOp),
        paint(puppet.skin_shade))
    if rim:
        rm = skia.Path(head)
        rm.offset(-light_dir * 11, 4)
        canvas.drawPath(
            skia.Op(head, rm, skia.PathOp.kDifference_PathOp),
            paint(rim, 215))
    canvas.restore()

    # slick hair cap
    if puppet.hair == 'slick':
        o = skia.Rect(-R - 4, -R - 5, R + 4, R + 3)
        hp = skia.Path()
        hp.moveTo(-R - 4, -4)
        hp.arcTo(o, 181, 178, False)
        fs = face * 14
        hp.cubicTo(R - 6, -40, 56 + fs, -70, 4 + fs, -62)
        hp.cubicTo(-36 + fs, -58, -78, -44, -R - 4, -4)
        hp.close()
        fill_then_outline(canvas, hp, puppet.hair_color, lw)
        # subtle highlight arc
        shn = skia.Path()
        shn.addArc(skia.Rect(-R + 20, -R + 14, R - 20, R - 14),
                   208 if light_dir < 0 else 282, 50)
        canvas.drawPath(shn, stroke_paint(lw * 1.3, (92, 96, 122)))

    canvas.drawPath(head, stroke_paint(lw))

    # hat
    if puppet.hat:
        crown = skia.Path()
        crown.moveTo(-R + 6, -56)
        crown.cubicTo(-R - 2, -R - 82, R + 2, -R - 82, R - 6, -56)
        crown.close()
        fill_then_outline(canvas, crown, puppet.hat_color, lw)
        canvas.save()
        canvas.clipPath(crown, doAntiAlias=True)
        canvas.drawRect(skia.Rect(-R, -86, R, -56), paint(puppet.hat_band))
        canvas.drawLine(-R, -86, R, -86, stroke_paint(lw * 0.7))
        canvas.restore()
        canvas.drawPath(crown, stroke_paint(lw))
        draw_oval(canvas, -R - 40, -70, R + 40, -40,
                  puppet.hat_color, lw)

    # ---- face: eyes, brows, glasses, mouth
    fx = face * 40
    eyy = -6
    for ex0 in (-30, 30):
        ex = ex0 + fx
        far = (face > 0 and ex0 > 0) or (face < 0 and ex0 < 0)
        sq = 1 - 0.3 * abs(face) if far else 1.0
        if eyes == 'wide':
            draw_oval(canvas, ex - 17 * sq, eyy - 17,
                      ex + 17 * sq, eyy + 17, '#FBFBF7', lw * 0.7)
            canvas.drawOval(skia.Rect(ex - 5.5 * sq, eyy - 5.5,
                                       ex + 5.5 * sq, eyy + 5.5),
                            paint(THEME.ink))
        elif eyes == 'closed':
            e = skia.Path()
            e.moveTo(ex - 11 * sq, eyy)
            e.quadTo(ex, eyy + 9, ex + 11 * sq, eyy)
            canvas.drawPath(e, stroke_paint(lw * 0.8))
        elif eyes == 'half':
            canvas.save()
            canvas.clipRect(skia.Rect(ex - 20, eyy - 3,
                                       ex + 20, eyy + 20))
            canvas.drawOval(skia.Rect(ex - 6.5 * sq, eyy - 9,
                                       ex + 6.5 * sq, eyy + 9),
                            paint(THEME.ink))
            canvas.restore()
            canvas.drawLine(ex - 13 * sq, eyy - 4,
                            ex + 13 * sq, eyy - 4,
                            stroke_paint(lw * 0.8))
        else:  # 'dot' default
            canvas.drawOval(skia.Rect(ex - 5.5 * sq, eyy - 8,
                                       ex + 5.5 * sq, eyy + 8),
                            paint(THEME.ink))
            canvas.drawCircle(ex + 1.5, eyy - 3, 1.8,
                              paint((255, 255, 255), 220))
        # brows
        inner = 1 if ex0 < 0 else -1
        by = eyy - 29 - brow * 9
        canvas.drawLine(
            ex - 13 * sq,
            by + (brow_tilt * 7 if inner < 0 else -brow_tilt * 7),
            ex + 13 * sq,
            by + (brow_tilt * 7 if inner > 0 else -brow_tilt * 7),
            stroke_paint(lw * 0.78))

    # glasses
    if puppet.glasses:
        for ex0 in (-30, 30):
            ex = ex0 + fx
            far = (face > 0 and ex0 > 0) or (face < 0 and ex0 < 0)
            sq = 1 - 0.3 * abs(face) if far else 1.0
            g = skia.Path()
            g.addOval(skia.Rect(ex - 24 * sq, eyy - 24,
                                 ex + 24 * sq, eyy + 24))
            canvas.drawPath(g, paint((225, 240, 255), 55))
            canvas.drawPath(g, stroke_paint(lw * 0.7))
        canvas.drawLine(fx - 7, eyy - 3, fx + 7, eyy - 3,
                        stroke_paint(lw * 0.7))

    # moustache
    mx, my = face * 34, 42
    if puppet.moustache:
        mu = skia.Path()
        mu.moveTo(mx, my - 20)
        mu.cubicTo(mx - 12, my - 28, mx - 30, my - 22, mx - 40, my - 30)
        mu.cubicTo(mx - 30, my - 10, mx - 12, my - 12, mx, my - 15)
        mu.cubicTo(mx + 12, my - 12, mx + 30, my - 10, mx + 40, my - 30)
        mu.cubicTo(mx + 30, my - 22, mx + 12, my - 28, mx, my - 20)
        mu.close()
        canvas.drawPath(mu, paint(puppet.hair_color))

    # mouth shapes
    if mouth == 'smile':
        m = skia.Path()
        m.moveTo(mx - 17, my - 2)
        m.quadTo(mx, my + 13, mx + 17, my - 2)
        canvas.drawPath(m, stroke_paint(lw * 0.8))
    elif mouth == 'smirk':
        d = 1 if face >= 0 else -1
        m = skia.Path()
        m.moveTo(mx - 15 * d, my + 3)
        m.quadTo(mx + 4 * d, my + 12, mx + 20 * d, my - 6)
        canvas.drawPath(m, stroke_paint(lw * 0.8))
    elif mouth == 'flat':
        canvas.drawLine(mx - 12, my + 2, mx + 12, my + 2,
                        stroke_paint(lw * 0.8))
    elif mouth == 'o':
        draw_oval(canvas, mx - 8, my - 9, mx + 8, my + 11,
                  '#5A1A1E', lw * 0.7)
    elif mouth == 'mid':
        draw_oval(canvas, mx - 12, my - 4, mx + 12, my + 10,
                  '#5A1A1E', lw * 0.7)
    elif mouth == 'open':
        mp = skia.Path()
        mp.moveTo(mx - 20, my - 5); mp.lineTo(mx + 20, my - 5)
        mp.cubicTo(mx + 19, my + 24, mx - 19, my + 24, mx - 20, my - 5)
        mp.close()
        canvas.drawPath(mp, paint('#5A1A1E'))
        canvas.save()
        canvas.clipPath(mp, doAntiAlias=True)
        canvas.drawRect(skia.Rect(mx - 22, my - 6, mx + 22, my + 2),
                        paint('#FAFAF4'))
        canvas.drawOval(skia.Rect(mx - 11, my + 9, mx + 11, my + 26),
                        paint('#D05860'))
        canvas.restore()
        canvas.drawPath(mp, stroke_paint(lw * 0.7))

    # sparkle on a grin
    if sparkle > 0:
        k = pop_in(sparkle) * (1 if sparkle < 1
                                 else max(0, 2 - sparkle))
        sx_ = mx + 26 * (1 if face >= 0 else -1)
        sy_ = my - 8
        st = skia.Path()
        for i in range(8):
            r_ = (20 if i % 2 == 0 else 5) * k
            a = i * math.pi / 4
            (st.moveTo if i == 0 else st.lineTo)(
                sx_ + r_ * math.cos(a), sy_ + r_ * math.sin(a))
        st.close()
        canvas.drawPath(st, paint('#FFFFFF'))

    # sweat drop
    if sweat >= 0:
        sx0 = (-1 if face > 0 else 1) * 62
        sy0 = -66 + 30 * (sweat % 1.0)
        d = skia.Path()
        d.moveTo(sx0, sy0 - 19)
        d.cubicTo(sx0 + 12, sy0 - 3, sx0 + 11, sy0 + 10, sx0, sy0 + 10)
        d.cubicTo(sx0 - 11, sy0 + 10, sx0 - 12, sy0 - 3, sx0, sy0 - 19)
        d.close()
        fill_then_outline(canvas, d, '#8FC8EE', lw * 0.7)

    canvas.restore()
    canvas.restore()


def walk_legs(phase: float, stride: float = 46, lift: float = 20):
    """Return a `legs=` argument for render_puppet based on walking phase."""
    a = math.sin(phase)
    return [(-10, a * stride, max(0, math.cos(phase)) * lift),
            (10, -a * stride, max(0, -math.cos(phase)) * lift)]


# ═══════════════════════════════════════════════════════════════════════════
# Lip sync — derive per-frame mouth shapes from a voice WAV
# ═══════════════════════════════════════════════════════════════════════════

def rms_mouth_track(wav_path: str, hold_frames: Optional[int] = None,
                    fps: int = FPS) -> list[str]:
    """Return a list of 'open' / 'mid' / 'closed' strings, one per frame,
    derived from the audio RMS envelope. Transitions must hold for at least
    `hold_frames` frames to give the cutout-puppet feel."""
    hold = hold_frames if hold_frames is not None else THEME.mouth_hold_frames
    s, sr = sf.read(wav_path)
    if s.ndim > 1:
        s = s.mean(axis=1)
    hop = sr // fps
    n_frames = len(s) // hop + 1
    rms_values = np.array([
        math.sqrt(np.mean(s[i * hop:(i + 1) * hop] ** 2) + 1e-12)
        for i in range(n_frames)
    ])
    peak = rms_values.max()
    out = []
    current = 'closed'
    held = hold
    for v in rms_values:
        target = ('open' if v > 0.45 * peak
                  else 'mid' if v > 0.14 * peak
                  else 'closed')
        if target != current and held >= hold:
            current = target
            held = 0
        held += 1
        out.append(current)
    if out:
        out[-1] = 'closed'
    return out


# ═══════════════════════════════════════════════════════════════════════════
# Shot render loop — camera, whips, bloom, encode
# ═══════════════════════════════════════════════════════════════════════════

def render_shot(shot_name: str, start_s: float, end_s: float,
                draw_fn, out_path: str,
                zoom: tuple = (1.0, 1.07), focus: tuple = (960, 540),
                whip_in: bool = False, whip_out: bool = False,
                vignette_strength: Optional[float] = None,
                is_card: bool = False, crf: int = 17):
    """Render one shot of frames. draw_fn(canvas, t) draws a single frame
    at absolute time t seconds. The render loop handles camera push, whips,
    bloom and encoding."""
    n0 = round(start_s * FPS)
    n1 = round(end_s * FPS)
    surface = skia.Surface(RES_W, RES_H)
    canvas = surface.getCanvas()
    tmp_path = out_path + ".tmp.mp4"
    proc = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "bgra",
        "-s", f"{RES_W}x{RES_H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-crf", str(crf), "-preset", "medium",
        "-pix_fmt", "yuv420p", tmp_path
    ], stdin=subprocess.PIPE)

    for f in range(n0, n1):
        t = f / FPS
        progress = cosine_ease((f - n0) / max(n1 - n0 - 1, 1))
        wx = sigma = 0
        if whip_out and n1 - f <= 5:
            wx = -((6 - (n1 - f)) ** 2) * (THEME.whip_blur_sigma / 1.0)
            sigma = (6 - (n1 - f)) * 16
        if whip_in and f - n0 < 4:
            wx = (4 - (f - n0)) ** 2 * (THEME.whip_blur_sigma * 1.5)
            sigma = (4 - (f - n0)) * 18

        canvas.clear(rgb((0, 0, 0)))
        canvas.save()
        canvas.translate(RES_W / 2 + wx, RES_H / 2)
        zz = lerp(zoom[0], zoom[1], progress)
        canvas.scale(zz, zz)
        canvas.translate(-focus[0], -focus[1])
        draw_fn(canvas, t)
        canvas.restore()
        if not is_card:
            finish_frame(surface)
            draw_vignette(canvas, vignette_strength)
        if sigma:
            img = surface.makeImageSnapshot()
            canvas.clear(rgb((0, 0, 0)))
            bp = skia.Paint()
            bp.setImageFilter(skia.ImageFilters.Blur(
                sigma, 0.01, skia.TileMode.kClamp))
            canvas.drawImage(img, 0, 0, skia.SamplingOptions(), bp)
        frame = surface.makeImageSnapshot().toarray(
            colorType=skia.kBGRA_8888_ColorType)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    rc = proc.wait()
    if rc == 0:
        os.replace(tmp_path, out_path)
        print(f"[storyforge] shot '{shot_name}' -> {out_path}  "
              f"({n1 - n0} frames, {end_s - start_s:.2f}s)")
    else:
        print(f"[storyforge] shot '{shot_name}' FAILED (ffmpeg rc={rc})",
              file=sys.stderr)


def concat_shots(shot_paths: list, out_path: str):
    """ffmpeg concat demuxer across shot MP4s. All shots must share codec/fps/size."""
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt',
                                      delete=False) as f:
        for p in shot_paths:
            f.write(f"file '{os.path.abspath(p)}'\n")
        list_file = f.name
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", list_file,
        "-c", "copy", out_path
    ], check=True)
    os.unlink(list_file)
    print(f"[storyforge] concat -> {out_path}")


# ═══════════════════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    profile = os.environ.get("STORYFORGE_PROFILE")
    if profile and os.path.exists(profile):
        load_theme(profile)
        print(f"[storyforge] theme loaded from {profile}")

    if len(sys.argv) < 2:
        print("Usage:", file=sys.stderr)
        print("  puppet_engine.py probe", file=sys.stderr)
        print("  puppet_engine.py stills t1,t2,...", file=sys.stderr)
        print("  puppet_engine.py shot <name> <start_s> <end_s> <out.mp4>",
              file=sys.stderr)
        sys.exit(2)

    mode = sys.argv[1]
    if mode == "probe":
        print(f"storyforge THEME:")
        for k, v in asdict(THEME).items():
            if not k.startswith('_'):
                print(f"  {k}: {v}")
        print(f"Fonts:")
        print(f"  hand   -> {THEME._font_hand_path}")
        print(f"  label  -> {THEME._font_label_path}")
        print(f"  marker -> {THEME._font_marker_path}")
    elif mode == "stills":
        # placeholder; scene_lib provides draw functions
        print("Use scene_lib or a per-video driver script to render stills.",
              file=sys.stderr)
    elif mode == "shot":
        print("Driver scripts call render_shot() directly. See scene_lib.py.",
              file=sys.stderr)
    else:
        print(f"Unknown mode: {mode}", file=sys.stderr)
        sys.exit(2)
