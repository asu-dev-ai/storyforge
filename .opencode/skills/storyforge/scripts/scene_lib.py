"""
storyforge scene_lib.py — scene templates the shot plan references.

Each scene function accepts a skia canvas and keyword arguments describing
what's in the scene, then draws the set (background, props, furniture, lights)
into the current canvas transform. The puppet is rendered on top by the
driver script via render_puppet().

Scene types the master prompt may emit:
  - office_wide
  - hotel_suite_interior
  - hotel_suite_closeup
  - top_down_table
  - street_night
  - map_dotted_route
  - black_chapter_card           (via puppet_engine.render_chapter_card)
  - polaroid_ending
  - lower_third                  (overlay — call on top of a scene)
"""
from __future__ import annotations
import math
import os
import random
import skia

from puppet_engine import (
    RES_W, RES_H, THEME,
    rgb, hx, color_of, paint, shader_paint, stroke_paint,
    gradient_radial, gradient_linear,
    draw_rrect, draw_circle, draw_oval, draw_poly, draw_line, draw_label,
    apply_night_pass, add_glow_point, build_cone_path,
    draw_vignette, finish_frame, begin_depth_blur,
    fill_then_outline, cosine_ease, snap_overshoot, pop_in,
    frame_k, clamp01, lerp,
)


# ═══════════════════════════════════════════════════════════════════════════
# scene: office_wide — the default narrator-shot interior
# ═══════════════════════════════════════════════════════════════════════════

def draw_office_wide(canvas, t: float = 0, lamp_on: bool = True,
                     night: bool = True, puppet_feet=(960, 980)):
    """Striped wall + wainscot + floor + window to a night city + desk +
    banker lamp + wall decor. Night lighting with lamp and window pools."""
    # wall
    canvas.drawRect(skia.Rect(0, 0, RES_W, 780), paint('#5B4A3C'))
    # wall stripes
    for x in range(0, RES_W, 92):
        canvas.drawRect(skia.Rect(x, 0, x + 32, 780),
                         paint((255, 255, 255), 10))
    # wainscot
    canvas.drawRect(skia.Rect(0, 650, RES_W, 780), paint('#3A2F26'))
    draw_line(canvas, 0, 650, RES_W, 650, 4, (20, 16, 14))
    # floor (rug + boards)
    canvas.drawRect(skia.Rect(0, 780, RES_W, RES_H), paint('#3B2A1E'))
    for x in range(0, RES_W, 160):
        draw_line(canvas, x, 780, x, RES_H, 2, (30, 20, 16))
    # rug
    draw_rrect(canvas, 400, 920, 1520, RES_H - 10,
               '#7A1F24', line_w=4, radius=14)
    draw_rrect(canvas, 480, 950, 1440, RES_H - 40,
               '#8E2A30', line_w=0, radius=10)

    # window with night city
    win_x0, win_y0, win_x1, win_y1 = 1180, 110, 1760, 560
    draw_rrect(canvas, win_x0, win_y0, win_x1, win_y1,
               '#0F1428', line_w=6, radius=8)
    # city silhouette inside the window
    canvas.save()
    canvas.clipRect(skia.Rect(win_x0, win_y0, win_x1, win_y1))
    # sky gradient
    canvas.drawRect(skia.Rect(win_x0, win_y0, win_x1, win_y1),
                    shader_paint(gradient_linear(
                        (win_x0, win_y0), (win_x0, win_y1),
                        [hx('#1C2440'), hx('#0B1226')])))
    # buildings
    for i, x in enumerate(range(win_x0 - 40, win_x1 + 40, 90)):
        h_ = 180 + (i * 37 + 11) % 180
        canvas.drawRect(skia.Rect(x, win_y1 - h_, x + 70, win_y1),
                         paint((16, 20, 36)))
        # lit windows
        for r in range(h_ // 40):
            for c in range(3):
                if (i + r + c) % 4 != 2:
                    continue
                wx, wy = x + 10 + c * 20, win_y1 - h_ + 20 + r * 40
                canvas.drawRect(skia.Rect(wx, wy, wx + 8, wy + 14),
                                 paint('#F5D98A'))
    # moon
    canvas.drawCircle(win_x0 + 90, win_y0 + 100, 30,
                      paint('#F8ECBE'))
    canvas.restore()
    # window frame cross
    draw_line(canvas, (win_x0 + win_x1) / 2, win_y0,
              (win_x0 + win_x1) / 2, win_y1, 5, THEME.ink)
    draw_line(canvas, win_x0, (win_y0 + win_y1) / 2,
              win_x1, (win_y0 + win_y1) / 2, 5, THEME.ink)
    # curtains
    for side, x0 in ((-1, win_x0 - 60), (1, win_x1)):
        canvas.save()
        canvas.translate(x0 + 30, win_y0)
        for i in range(6):
            canvas.drawRect(skia.Rect(-30 + side * i * 8, 0,
                                       30 + side * i * 8, win_y1 - win_y0),
                             paint('#5A1C20'))
            draw_line(canvas, -30 + side * i * 8, 0,
                      -30 + side * i * 8, win_y1 - win_y0, 2, (30, 10, 14))
        canvas.restore()

    # wall clock
    draw_circle(canvas, 420, 240, 60, '#F6EED4', 6)
    for a in range(0, 360, 30):
        ax = 420 + 50 * math.cos(math.radians(a - 90))
        ay = 240 + 50 * math.sin(math.radians(a - 90))
        canvas.drawCircle(ax, ay, 3, paint(THEME.ink))
    # hands
    draw_line(canvas, 420, 240, 420 + 32, 240 - 12, 5, THEME.ink)
    draw_line(canvas, 420, 240, 420 - 8, 240 + 42, 5, THEME.ink)

    # framed picture
    draw_rrect(canvas, 220, 380, 380, 540, '#C58B4A', 6, 6)
    canvas.drawRect(skia.Rect(238, 398, 362, 522), paint('#2F3B5C'))
    draw_circle(canvas, 290, 450, 20, '#F5E39F', 4)
    draw_line(canvas, 238, 490, 362, 490, 4, (80, 60, 40))

    # desk
    canvas.drawRect(skia.Rect(620, 800, 1420, 970),
                     paint('#5A3A20'))
    draw_line(canvas, 620, 800, 1420, 800, 6, (28, 18, 10))
    draw_line(canvas, 620, 970, 1420, 970, 6, (28, 18, 10))
    # drawer fronts
    for i in range(3):
        x0 = 640 + i * 120
        draw_rrect(canvas, x0, 820, x0 + 100, 940,
                   '#6B4A2B', 4, 6)
        canvas.drawCircle(x0 + 50, 880, 5, paint(THEME.ink))

    # banker lamp
    lamp_x, lamp_y = 740, 720
    canvas.drawRect(skia.Rect(lamp_x - 6, lamp_y, lamp_x + 6, 800),
                     paint('#2E2E38'))
    draw_oval(canvas, lamp_x - 70, lamp_y - 40, lamp_x + 70, lamp_y + 10,
              '#2F6B4E', 5)
    # rays (if lamp on)
    if lamp_on:
        for a in range(-60, 61, 15):
            rad = math.radians(a + 90)
            canvas.drawLine(lamp_x, lamp_y + 10,
                             lamp_x + 80 * math.cos(rad),
                             lamp_y + 10 + 80 * math.sin(rad),
                             stroke_paint(3, (240, 210, 140), 180))

    # phone (small)
    draw_rrect(canvas, 1200, 740, 1360, 800, '#1E1E26', 5, 10)
    draw_rrect(canvas, 1220, 756, 1340, 786, '#3A3A48', 3, 4)

    # NIGHT PASS: multiply darkness, punch holes for lamp + window + floor spill
    if night:
        window_path = skia.Path()
        window_path.addRRect(skia.RRect.MakeRectXY(
            skia.Rect(win_x0 - 60, win_y0 - 20,
                       win_x1 + 60, win_y1 + 40), 30, 30))
        lights = [
            ('oval', lamp_x, lamp_y + 60, 280, 170, 0.92),
            ('path', window_path, 0.70, 30),
            ('oval', 960, 980, 260, 110, 0.65),
            ('oval', puppet_feet[0], puppet_feet[1] - 130, 170, 230, 0.78),
        ]
        apply_night_pass(canvas, lights)
        if lamp_on:
            add_glow_point(canvas, lamp_x, lamp_y - 8, 48,
                           '#FFE19B', 0.9)


# ═══════════════════════════════════════════════════════════════════════════
# scene: hotel_suite_interior — ornate version of office
# ═══════════════════════════════════════════════════════════════════════════

def draw_hotel_suite_interior(canvas, t: float = 0, puppet_feet=(960, 1000)):
    # richer wall
    canvas.drawRect(skia.Rect(0, 0, RES_W, 720), paint('#4A2E2E'))
    for x in range(0, RES_W, 72):
        canvas.drawRect(skia.Rect(x + 24, 0, x + 32, 720),
                         paint((255, 220, 180), 12))
    canvas.drawRect(skia.Rect(0, 640, RES_W, 720), paint('#2A1A1A'))
    draw_line(canvas, 0, 640, RES_W, 640, 4, (20, 10, 10))
    canvas.drawRect(skia.Rect(0, 720, RES_W, RES_H), paint('#1F1510'))
    # ornate carpet
    draw_rrect(canvas, 200, 820, RES_W - 200, RES_H - 10,
               '#5B1D22', line_w=5, radius=20)
    for i in range(5):
        y = 870 + i * 38
        draw_line(canvas, 320, y, RES_W - 320, y, 3, (160, 120, 60))
    # ornate window
    win_x0, win_y0, win_x1, win_y1 = 1240, 120, 1780, 580
    draw_rrect(canvas, win_x0 - 20, win_y0 - 20, win_x1 + 20, win_y1 + 20,
               '#7A5B2C', 6, 16)
    canvas.save()
    canvas.clipRect(skia.Rect(win_x0, win_y0, win_x1, win_y1))
    canvas.drawRect(skia.Rect(win_x0, win_y0, win_x1, win_y1),
                    shader_paint(gradient_linear(
                        (win_x0, win_y0), (win_x0, win_y1),
                        [hx('#1C2440'), hx('#0B1226')])))
    for i, x in enumerate(range(win_x0 - 40, win_x1 + 40, 70)):
        h_ = 150 + (i * 51 + 7) % 220
        canvas.drawRect(skia.Rect(x, win_y1 - h_, x + 54, win_y1),
                         paint((14, 18, 32)))
        for r in range(h_ // 40):
            for c in range(2):
                if (i + r + c) % 3 != 1:
                    continue
                wx, wy = x + 10 + c * 22, win_y1 - h_ + 20 + r * 40
                canvas.drawRect(skia.Rect(wx, wy, wx + 8, wy + 14),
                                 paint('#F5D98A'))
    canvas.restore()

    # chandelier (central ceiling fixture)
    cx, cy = RES_W / 2, 120
    draw_line(canvas, cx, 0, cx, cy, 4, (50, 36, 20))
    draw_oval(canvas, cx - 90, cy - 20, cx + 90, cy + 60, '#9A7A3A', 5)
    for i in range(5):
        ax = cx - 70 + i * 35
        draw_line(canvas, ax, cy + 30, ax, cy + 70, 4, (120, 90, 40))
        add_glow_point(canvas, ax, cy + 76, 24, '#FFE1A3', 0.9)

    # ornate desk + chairs omitted for simplicity; narrator shot commonly closes to a desk subset
    canvas.drawRect(skia.Rect(500, 820, 1420, 970),
                     paint('#3C2615'))
    draw_line(canvas, 500, 820, 1420, 820, 6, (18, 10, 6))

    lights = [
        ('path', _rect_path(win_x0 - 30, win_y0 - 20, win_x1 + 30, win_y1 + 30),
         0.72, 32),
        ('oval', puppet_feet[0], puppet_feet[1] - 120, 200, 240, 0.80),
        ('oval', cx, cy + 80, 320, 170, 0.70),
    ]
    apply_night_pass(canvas, lights)


def _rect_path(x0, y0, x1, y1) -> skia.Path:
    p = skia.Path()
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect(x0, y0, x1, y1), 24, 24))
    return p


# ═══════════════════════════════════════════════════════════════════════════
# scene: hotel_suite_closeup — big head over a blurred interior
# ═══════════════════════════════════════════════════════════════════════════

def draw_hotel_closeup_backdrop(canvas, t: float = 0,
                                 lamp_right: bool = True):
    """Soft blurred interior for a close-up. Draw the puppet on top at s~2.15,
    feet y~1390."""
    canvas.save()
    begin_depth_blur(canvas, 13)
    # scaled-up office draw
    canvas.save()
    canvas.translate(RES_W / 2, RES_H / 2)
    canvas.scale(1.5, 1.5)
    canvas.translate(-RES_W / 2, -RES_H / 2)
    draw_hotel_suite_interior(canvas, t)
    canvas.restore()
    canvas.restore()  # end blur layer
    # centre pool for the subject
    lights = [('oval', 960, 540, 380, 480, 0.92)]
    apply_night_pass(canvas, lights)


# ═══════════════════════════════════════════════════════════════════════════
# scene: top_down_table — paperwork / handshakes / exchange of goods
# ═══════════════════════════════════════════════════════════════════════════

def draw_top_down_table(canvas, t: float = 0,
                         docs: int = 2, show_cash: bool = False,
                         show_stamp: Optional[str] = None,
                         stamp_t0: float = 0):
    # green felt strips top + bottom
    canvas.drawRect(skia.Rect(0, 0, RES_W, 110), paint('#1E3A24'))
    canvas.drawRect(skia.Rect(0, RES_H - 110, RES_W, RES_H),
                     paint('#1E3A24'))
    # cream desk surface with speckles
    canvas.drawRect(skia.Rect(0, 110, RES_W, RES_H - 110),
                    shader_paint(gradient_radial(
                        RES_W / 2, RES_H / 2, RES_W * 0.6,
                        [hx('#E8DEC2'), hx('#CBBE9C')], [0, 1])))
    rng = random.Random(7)
    for _ in range(140):
        x = rng.randint(0, RES_W); y = rng.randint(120, RES_H - 120)
        canvas.drawCircle(x, y, 1.3, paint((60, 50, 30), 100))

    # documents (rotated rectangles with handwritten labels)
    for i in range(docs):
        canvas.save()
        cx, cy = 480 + i * 400, 460 + (i % 2) * 150
        canvas.translate(cx, cy); canvas.rotate(-6 + i * 11)
        draw_rrect(canvas, -170, -220, 170, 220, '#F8F2DD', 5, 6)
        # typed lines
        for ln in range(5):
            y_ = -170 + ln * 60
            draw_line(canvas, -140, y_, 140, y_, 3, (80, 70, 40))
        canvas.restore()

    if show_cash:
        for i in range(5):
            canvas.save()
            cx, cy = 1250 + i * 18, 640 + i * 10
            canvas.translate(cx, cy); canvas.rotate(10 - i * 3)
            draw_rrect(canvas, -140, -70, 140, 70, '#B8D6B0', 4, 6)
            # oval portrait
            draw_oval(canvas, -40, -32, 40, 32, '#F2EAD1', 3)
            draw_label(canvas, "100", 0, 44, 30, THEME.ink,
                       font_name='label', align='center', skew=0)
            canvas.restore()

    if show_stamp:
        age = clamp01((t - stamp_t0) / 0.25)
        if age > 0:
            k = 2.4 - 1.4 * snap_overshoot(age, 2.2)
            canvas.save()
            canvas.translate(1050, 420)
            canvas.rotate(-10)
            canvas.scale(k, k)
            draw_rrect(canvas, -170, -60, 170, 60,
                       (0, 0, 0, 0), line_w=8, radius=8)
            draw_rrect(canvas, -162, -52, 162, 52,
                       (0, 0, 0, 0), line_w=4, radius=6)
            draw_label(canvas, show_stamp, 0, 24, 68,
                       THEME.accent_red, font_name='marker',
                       align='center', stroke_w=0, skew=0)
            canvas.restore()


# ═══════════════════════════════════════════════════════════════════════════
# scene: street_night — building silhouettes + street lamp + character walks in
# ═══════════════════════════════════════════════════════════════════════════

def draw_street_night(canvas, t: float = 0, lamp_x: float = 520,
                      puppet_feet=(960, 960)):
    # sky
    canvas.drawRect(skia.Rect(0, 0, RES_W, 700),
                    shader_paint(gradient_linear(
                        (0, 0), (0, 700),
                        [hx('#1A1F3B'), hx('#0A0E20')])))
    # distant city blur silhouette
    begin_depth_blur(canvas, 6)
    for i, x in enumerate(range(-40, RES_W + 40, 110)):
        h_ = 120 + (i * 29 + 13) % 220
        canvas.drawRect(skia.Rect(x, 580 - h_, x + 80, 700),
                         paint((22, 26, 54)))
    canvas.restore()
    # mid-ground buildings
    for i, x in enumerate(range(-40, RES_W + 40, 180)):
        h_ = 220 + (i * 41 + 7) % 280
        canvas.drawRect(skia.Rect(x, 700 - h_, x + 160, 820),
                         paint((28, 30, 48)))
        # lit windows
        for r in range(h_ // 60):
            for c in range(3):
                if (i + r + c) % 3 != 2:
                    continue
                wx, wy = x + 20 + c * 40, 700 - h_ + 20 + r * 60
                canvas.drawRect(skia.Rect(wx, wy, wx + 18, wy + 28),
                                 paint('#F5D98A'))
        draw_line(canvas, x, 700 - h_, x + 160, 700 - h_, 4, THEME.ink)
    # shop front
    draw_rrect(canvas, 760, 620, 1180, 820, '#3A2518', 5, 4)
    # awning stripes
    for i in range(10):
        canvas.drawRect(skia.Rect(760 + i * 42, 620, 790 + i * 42, 680),
                         paint('#BF3C3C' if i % 2 == 0 else '#F2EAD1'))
    # sidewalk
    canvas.drawRect(skia.Rect(0, 820, RES_W, 880),
                     paint('#555050'))
    draw_line(canvas, 0, 880, RES_W, 880, 4, THEME.ink)
    # road
    canvas.drawRect(skia.Rect(0, 880, RES_W, RES_H),
                     paint('#1A1816'))
    for x in range(0, RES_W, 160):
        canvas.drawRect(skia.Rect(x, 980, x + 80, 992),
                         paint('#C8B072'))

    # street lamp
    canvas.drawRect(skia.Rect(lamp_x - 6, 400, lamp_x + 6, 820),
                     paint('#2A2420'))
    draw_oval(canvas, lamp_x - 36, 360, lamp_x + 36, 420,
              '#FFCB6B', 5)
    add_glow_point(canvas, lamp_x, 390, 46, '#FFE1A3', 0.95)

    # cone of light (visible volumetric)
    cone = build_cone_path(lamp_x, 420, 60, 320, 460)
    canvas.drawPath(cone, shader_paint(
        gradient_linear((lamp_x, 420), (lamp_x, 880),
                        [hx('#FFE1A3', 150),
                         hx('#FFE1A3', 60),
                         hx('#FFE1A3', 0)],
                        [0, 0.55, 1]),
        blend=skia.BlendMode.kPlus, blur=20))

    # NIGHT PASS
    lights = [
        ('oval', lamp_x, 760, 300, 160, 0.90),
        ('path', cone, 0.90, 24),
        ('oval', puppet_feet[0], puppet_feet[1] - 120, 160, 230, 0.75),
    ]
    apply_night_pass(canvas, lights)


# ═══════════════════════════════════════════════════════════════════════════
# scene: map_dotted_route — navy map with glowing cities and animated route
# ═══════════════════════════════════════════════════════════════════════════

def draw_map_dotted_route(canvas, t: float = 0,
                          waypoints=None, start_t: float = 0,
                          duration: float = 3.0,
                          city_labels=None,
                          map_image_path: str | None = None):
    # background: optional real map image, else rich procedural map
    drew_image = False
    if map_image_path and os.path.exists(map_image_path):
        try:
            img = skia.Image.open(map_image_path)
            if img:
                src = skia.Rect.MakeWH(img.width(), img.height())
                dst = skia.Rect.MakeWH(RES_W, RES_H)
                canvas.drawImageRect(img, src, dst, skia.SamplingOptions(skia.FilterMode.kLinear))
                # darken for readability
                canvas.drawRect(skia.Rect(0,0,RES_W,RES_H), paint((8,16,32), 110))
                drew_image = True
        except Exception:
            drew_image = False

    if not drew_image:
        # ocean gradient-ish layers
        canvas.drawRect(skia.Rect(0, 0, RES_W, RES_H), paint('#0B1A33'))
        for i in range(6):
            y = i * 180
            a = 35 + i*8
            canvas.drawRect(skia.Rect(0, y, RES_W, y+180), paint((18, 40, 78), a))
        # lat/long grid
        for x in range(0, RES_W, 120):
            draw_line(canvas, x, 0, x, RES_H, 1, (90, 130, 170), 55)
        for y in range(0, RES_H, 120):
            draw_line(canvas, 0, y, RES_W, y, 1, (90, 130, 170), 55)
        # stylized landmasses (rough continents silhouette feel)
        rng = random.Random(7)
        land_blobs = [
            (520, 430, 360, 220, '#2E5A3A'),
            (980, 520, 420, 260, '#315F3D'),
            (1380, 420, 280, 180, '#2A5538'),
            (720, 720, 260, 160, '#2F5C3B'),
        ]
        for cx,cy,rx,ry,col in land_blobs:
            p = skia.Path()
            pts=[]
            for ang in range(0,360,12):
                rad=math.radians(ang)
                jitter=1.0 + rng.uniform(-0.18,0.22)
                pts.append((cx + rx*jitter*math.cos(rad), cy + ry*jitter*math.sin(rad)*0.82))
            p.moveTo(*pts[0])
            for q in pts[1:]: p.lineTo(*q)
            p.close()
            canvas.drawPath(p, paint(col))
            canvas.drawPath(p, stroke_paint(3, (170, 210, 170), 140))
            # inland highlight
            p2 = skia.Path(); pts2=[]
            for ang in range(0,360,20):
                rad=math.radians(ang)
                jitter=0.72 + rng.uniform(-0.08,0.10)
                pts2.append((cx + rx*jitter*math.cos(rad), cy + ry*jitter*math.sin(rad)*0.78))
            p2.moveTo(*pts2[0])
            for q in pts2[1:]: p2.lineTo(*q)
            p2.close()
            canvas.drawPath(p2, paint((90,140,80), 55))

    # vignette overlay for depth
    draw_vignette(canvas, 0.35)

    # city dots
    cities = city_labels or [
        ((420, 520), 'SEVILLE'),
        ((760, 620), 'CAPE VERDE'),
        ((1180, 760), 'CAPE OF GOOD HOPE'),
        ((1500, 560), 'SPICE ISLANDS'),
    ]
    for (cx, cy), label in cities:
        add_glow_point(canvas, cx, cy, 18, '#FFD97A', 0.8)
        canvas.drawCircle(cx, cy, 7, paint('#FFECAF'))
        draw_label(canvas, label, cx + 18, cy - 10, 24, '#FFECAF', font_name='label', align='left')

    # animated route
    if not waypoints:
        waypoints = [(420,520),(620,650),(900,760),(1180,760),(1360,640),(1500,560)]
    u = clamp01((t - start_t) / max(duration, 1e-6))
    total_segs = len(waypoints) - 1
    Lp = u * total_segs
    route_path = skia.Path()
    route_path.moveTo(*waypoints[0])
    drawn_any=False
    for i in range(total_segs):
        if Lp <= i: break
        f = min(1.0, Lp - i)
        a,b = waypoints[i], waypoints[i+1]
        bx = a[0] + (b[0]-a[0])*f
        by = a[1] + (b[1]-a[1])*f
        if not drawn_any:
            route_path.moveTo(a[0],a[1]); drawn_any=True
        route_path.lineTo(bx,by)
        # dashed segment
        n_dash = max(1, int(math.dist(a,(bx,by)) // 22))
        for k in range(0,n_dash,2):
            p=k/max(n_dash,1); q=(k+1)/max(n_dash,1)
            x1=a[0]+(bx-a[0])*p; y1=a[1]+(by-a[1])*p
            x2=a[0]+(bx-a[0])*q; y2=a[1]+(by-a[1])*q
            canvas.drawLine(x1,y1,x2,y2, stroke_paint(5, (255, 204, 112), 220))
        if f>=1.0 and i==total_segs-1:
            pass
        # moving ship dot at head
        if f < 1.0 or i == total_segs-1:
            head=(bx,by)
    # draw head marker
    # compute head
    head = waypoints[0]
    for i in range(total_segs):
        if Lp <= i: break
        f=min(1.0,Lp-i); a,b=waypoints[i],waypoints[i+1]
        head=(a[0]+(b[0]-a[0])*f, a[1]+(b[1]-a[1])*f)
    add_glow_point(canvas, head[0], head[1], 16, '#FFCC66', 0.9)
    canvas.drawCircle(head[0], head[1], 6, paint('#FFF1C9'))



# ═══════════════════════════════════════════════════════════════════════════
# scene: polaroid_ending — freeze current frame into a tilted polaroid
# ═══════════════════════════════════════════════════════════════════════════

def draw_polaroid_overlay(canvas, inner_image: skia.Image, t: float,
                          flash_at: float, settle_at: float,
                          caption: str = "",
                          hero_center=(960, 540), hero_radius: float = 220):
    """Expects the caller to have captured a snapshot of the previous frame as
    inner_image. Shrinks + tilts it into a cream-bordered polaroid with a
    white flash and a red marker ring around the hero."""
    # start with black
    canvas.drawRect(skia.Rect(0, 0, RES_W, RES_H), paint((8, 6, 12)))
    # flash fade
    flash_age = (t - flash_at) / 0.22
    flash_alpha = max(0, 1 - flash_age)
    # settle animation 0..1
    settle_age = clamp01((t - settle_at) / 0.8)
    scale = lerp(1.0, 0.67, cosine_ease(settle_age))
    tilt_deg = lerp(0, -4, settle_age)

    canvas.save()
    canvas.translate(RES_W / 2, RES_H / 2)
    canvas.rotate(tilt_deg)
    canvas.scale(scale, scale)
    # polaroid cream backing
    w, h = RES_W + 40, RES_H + 180
    draw_rrect(canvas, -w / 2, -h / 2, w / 2, h / 2 - 20,
               '#F4EFE0', line_w=6, radius=12)
    # inner image
    canvas.drawImage(inner_image, -RES_W / 2, -RES_H / 2,
                     skia.SamplingOptions())
    # red marker circle around hero
    if settle_age > 0.4:
        ring_progress = clamp01((settle_age - 0.4) / 0.5)
        n = int(80 * ring_progress) + 4
        pts = []
        rng = random.Random(9)
        for i in range(n):
            th = -1.9 + 2 * math.pi * 1.08 * (i / 79.0)
            jit = 1 + 0.04 * math.sin(i * 0.7)
            px = hero_center[0] - RES_W / 2 + hero_radius * jit * math.cos(th)
            py = hero_center[1] - RES_H / 2 + hero_radius * 0.82 * jit * math.sin(th)
            pts.append((px, py))
        p = skia.Path()
        p.moveTo(*pts[0])
        for q in pts[1:]: p.lineTo(*q)
        canvas.drawPath(p, stroke_paint(10, (200, 36, 42)))

    # caption below
    if caption and settle_age > 0.6:
        alpha = clamp01((settle_age - 0.6) / 0.4)
        draw_label(canvas, caption, 0, h / 2 - 50, 68,
                   THEME.ink, font_name='hand', align='center',
                   skew=-0.08, alpha=alpha)

    canvas.restore()

    # white flash overlay (plus blend)
    if flash_alpha > 0:
        canvas.drawRect(skia.Rect(0, 0, RES_W, RES_H),
                        paint((255, 255, 255), int(230 * flash_alpha)))
