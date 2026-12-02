"""Render an advanced deterministic demo using the visual package.

Output:
  documentary_factory/visual/demo_output/advanced_demo.mp4
  documentary_factory/visual/demo_output/advanced_demo.png

Run:
  python -m documentary_factory.visual.demo_advanced
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import skia

try:
    from .animation import Timeline, ease_in_out as tl_ease, enter, exit, gesture_at, move_to
    from .asset_library import get_default_asset_library, get_style
    from .backgrounds import draw_office
    from .characters import Character, CharacterExpression, CharacterPose, CharacterSpec
    from .infographics import BarChart, LabelBox
    from .motion import Camera, apply_camera, ease_in_out, fade_alpha
    from .palette import hex_color
    from .primitives import Canvas
    from .quality import analyze_frame
except ImportError:  # pragma: no cover - direct script execution fallback
    from documentary_factory.visual.animation import Timeline, ease_in_out as tl_ease, enter, exit, gesture_at, move_to
    from documentary_factory.visual.asset_library import get_default_asset_library, get_style
    from documentary_factory.visual.backgrounds import draw_office
    from documentary_factory.visual.characters import Character, CharacterExpression, CharacterPose, CharacterSpec
    from documentary_factory.visual.infographics import BarChart, LabelBox
    from documentary_factory.visual.motion import Camera, apply_camera, ease_in_out, fade_alpha
    from documentary_factory.visual.palette import hex_color
    from documentary_factory.visual.primitives import Canvas
    from documentary_factory.visual.quality import analyze_frame


WIDTH = 1280
HEIGHT = 720
FPS = 30
DURATION_SECONDS = 5.0
FRAME_COUNT = int(FPS * DURATION_SECONDS)


ASSETS = get_default_asset_library()
STYLE = get_style("documentary")
PAL = STYLE.palette


CHARACTERS = [
    Character(
        CharacterSpec(
            name="Avery",
            skin=hex_color("#E2B08C"),
            hair=hex_color("#2E2A2A"),
            shirt=hex_color("#2E6F95"),
            pants=hex_color("#455A64"),
            accessory_type="glasses",
            clothing_detail="collar",
            hair_style="short",
            scale=1.0,
        )
    ),
    Character(
        CharacterSpec(
            name="Riley",
            skin=hex_color("#D79C7B"),
            hair=hex_color("#5A3825"),
            shirt=hex_color("#D97745"),
            pants=hex_color("#37474F"),
            accessory_type="badge",
            clothing_detail="jacket",
            hair_style="bun",
            scale=0.98,
        )
    ),
    Character(
        CharacterSpec(
            name="Noah",
            skin=hex_color("#C68642"),
            hair=hex_color("#1F2933"),
            shirt=hex_color("#4C956C"),
            pants=hex_color("#2F3E46"),
            accessory_type="headset",
            clothing_detail="hoodie",
            hair_style="short",
            scale=1.02,
        )
    ),
]


def _build_timeline() -> Timeline:
    tl = Timeline()
    # Camera cut marks (metadata for choreography)
    tl.add_cut(0.0, "wide")
    tl.add_cut(1.7, "mid")
    tl.add_cut(3.4, "close")
    # Camera x/y/zoom tracks
    tl.set("cam_x", 0.0, 0.0, "ease_in_out")
    tl.set("cam_x", 1.7, 40.0, "ease_in_out")
    tl.set("cam_x", 3.4, 90.0, "ease_in_out")
    tl.set("cam_x", 5.0, 120.0, "ease_in_out")
    tl.set("cam_y", 0.0, 0.0, "ease_in_out")
    tl.set("cam_y", 1.7, -8.0, "ease_in_out")
    tl.set("cam_y", 3.4, -14.0, "ease_in_out")
    tl.set("cam_y", 5.0, -10.0, "ease_in_out")
    tl.set("cam_zoom", 0.0, 1.0, "ease_in_out")
    tl.set("cam_zoom", 1.7, 1.03, "ease_in_out")
    tl.set("cam_zoom", 3.4, 1.06, "ease_in_out")
    tl.set("cam_zoom", 5.0, 1.08, "ease_in_out")
    # Gesture/event markers
    tl.add_event(1.0, "gesture", who="Avery", kind="point")
    tl.add_event(2.2, "gesture", who="Riley", kind="talk")
    tl.add_event(3.6, "gesture", who="Noah", kind="celebrate")
    return tl


TIMELINE = _build_timeline()


def build_scene(frame_idx: int) -> Canvas:
    t = frame_idx / FPS
    p = frame_idx / max(1, FRAME_COUNT - 1)
    cam = Camera(
        x=float(TIMELINE.value("cam_x", t, 0.0)),
        y=float(TIMELINE.value("cam_y", t, 0.0)),
        zoom=float(TIMELINE.value("cam_zoom", t, 1.0)),
    )

    canvas = Canvas(WIDTH, HEIGHT, PAL.background)

    # Background with subtle parallax
    canvas.save()
    apply_camera(canvas, Camera(x=cam.x * 0.25, y=cam.y * 0.25, zoom=1.0))
    draw_office(canvas, t=t, palette=PAL, camera_x=cam.x, camera_y=cam.y)
    # Additional scene props behind characters
    ASSETS.draw_prop("chart_board", canvas, 930 - cam.x * 0.15, 110, 210, 140, style=STYLE, title="Reach")
    ASSETS.draw_prop("map_pin", canvas, 1085 - cam.x * 0.12, 285, 0.9, style=STYLE)
    canvas.restore()

    # World layer
    canvas.save()
    apply_camera(canvas, cam)

    # Floor shadow
    canvas.round_rect(0, 560, WIDTH, 120, 0, hex_color("#000000", alpha=0.03))

    # Props in world space
    ASSETS.draw_prop("desk", canvas, 320, 520, 520, 20, style=STYLE)
    ASSETS.draw_prop("laptop", canvas, 520, 448, 1.0, style=STYLE)
    ASSETS.draw_prop("microphone", canvas, 430, 468, 0.8, style=STYLE)
    ASSETS.draw_prop("phone", canvas, 710, 488, 0.9, style=STYLE)
    ASSETS.draw_prop("document", canvas, 760, 452, 58, 74, style=STYLE, title="PLAN")

    # Character choreography
    # Avery: enters, walks, points at chart
    avery_enter = enter(t, 0.0, 0.8, from_x=-160)
    avery_walk_phase = (t * 0.9) % 1.0
    avery_pos = move_to(t, 0.0, 2.2, (220, 430), (390, 430), easing="ease_in_out")
    if t < 2.2:
        pose_a = CharacterPose.from_name("walking", phase=avery_walk_phase)
        expr_a = CharacterExpression.from_name("neutral")
    elif t < 3.4:
        g = gesture_at(t, 1.8, 1.4)
        pose_a = CharacterPose.from_name("pointing")
        pose_a.joints["shoulder_r"].rotation = -85 - g * 8
        pose_a.joints["elbow_r"].rotation = -5 - g * 4
        pose_a._sync_legacy_from_joints()
        expr_a = CharacterExpression.from_name("talking" if g > 0.2 else "happy")
    else:
        pose_a = CharacterPose.from_name("talk", t=t * 1.2)
        expr_a = CharacterExpression.from_name("talking")
    ax = avery_pos[0] + avery_enter["x_offset"]
    CHARACTERS[0].draw(canvas, ax, avery_pos[1], pose=pose_a, expression=expr_a, facing=1)

    # Riley: stands, reacts, talks
    riley_enter = enter(t, 0.2, 0.8, from_x=120)
    pose_r = CharacterPose.from_name("standing")
    pose_r.joints["neck"].rotation = 4 * math.sin(t * 1.5)
    pose_r._sync_legacy_from_joints()
    if t > 2.0:
        talk_g = gesture_at(t, 2.2, 1.6)
        pose_r = CharacterPose.from_name("talk", t=t * 1.3)
        pose_r.joints["shoulder_l"].rotation += talk_g * 12
        pose_r.joints["elbow_l"].rotation += talk_g * 8
        pose_r._sync_legacy_from_joints()
    expr_r = CharacterExpression.from_name("happy" if t > 1.2 else "neutral")
    if t > 3.8:
        expr_r = CharacterExpression.from_name("surprised")
    CHARACTERS[1].draw(canvas, 690 + riley_enter["x_offset"], 435, pose=pose_r, expression=expr_r, facing=-1)

    # Noah: walks in from right then celebrates
    noah_enter = enter(t, 0.6, 0.9, from_x=180)
    noah_pos = move_to(t, 0.6, 2.3, (1040, 438), (900, 438), easing="ease_out_cubic")
    if t < 2.9:
        pose_n = CharacterPose.from_name("walking", phase=(t * 0.95) % 1.0)
        expr_n = CharacterExpression.from_name("neutral")
    else:
        cel = gesture_at(t, 3.4, 1.5)
        pose_n = CharacterPose.from_name("celebrate", t=t * 1.1)
        pose_n.joints["spine"].rotation = -3 - cel * 2
        pose_n._sync_legacy_from_joints()
        expr_n = CharacterExpression.from_name("happy")
    CHARACTERS[2].draw(canvas, noah_pos[0] + noah_enter["x_offset"], noah_pos[1], pose=pose_n, expression=expr_n, facing=-1)

    # Foreground prop for depth
    ASSETS.draw_prop("document", canvas, 350, 505, 52, 34, style=STYLE, title="NOTES")

    canvas.restore()

    # Screen-space infographic overlay
    overlay_alpha = fade_alpha(t, fade_in=0.4, fade_out=0.5, duration=DURATION_SECONDS)
    overlay = Canvas(WIDTH, HEIGHT, skia.Color4f(0, 0, 0, 0))
    chart = BarChart(
        title="Content Pipeline",
        labels=["Find", "Write", "Edit", "Ship"],
        values=[35, 58, 76, 92],
        bar_color=PAL.primary,
        text_color=PAL.text,
    )
    chart.draw(overlay, 60, 52, 430, 250, progress=ease_in_out(min(1.0, p * 1.3)), palette=PAL)
    LabelBox("3-character procedural demo", color=hex_color("#FFF9F0", alpha=0.95), text_color=PAL.text).draw(overlay, 60, 320, padding=12, size=24)

    # Camera cut indicator / timeline info
    cut = TIMELINE.active_cut(t)
    cut_name = cut.name if cut else "wide"
    LabelBox(f"cut: {cut_name}", color=hex_color("#FFFFFF", alpha=0.85), text_color=PAL.muted).draw(overlay, 1060, 40, padding=10, size=20)
    LabelBox("walk / point / talk / celebrate", color=hex_color("#FFFFFF", alpha=0.82), text_color=PAL.muted).draw(overlay, 60, 372, padding=10, size=20)

    overlay_img = overlay.to_image()
    canvas.canvas.drawImage(overlay_img, 0, 0, skia.SamplingOptions(), skia.Paint(Alphaf=float(overlay_alpha)))

    canvas.text(f"t={t:0.2f}s  frame={frame_idx}", 960, 690, hex_color("#334155"), size=22)
    return canvas


def render_demo(output_dir: Path | None = None) -> dict:
    out = output_dir or Path(__file__).resolve().parent / "demo_output"
    out.mkdir(parents=True, exist_ok=True)
    png_path = out / "advanced_demo.png"
    mp4_path = out / "advanced_demo.mp4"

    png_frame_idx = 90  # 3.0s
    png_canvas = build_scene(png_frame_idx)
    png_canvas.save_png(png_path)
    report = analyze_frame(png_canvas)

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-pix_fmt",
        "rgba",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "18",
        "-preset",
        "veryfast",
        str(mp4_path),
    ]

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        assert proc.stdin is not None
        for i in range(FRAME_COUNT):
            frame = build_scene(i)
            proc.stdin.write(frame.to_numpy_rgba().tobytes())
        proc.stdin.close()
        stdout, stderr = proc.communicate(timeout=240)
    except Exception:
        proc.kill()
        proc.communicate()
        raise

    if proc.returncode != 0:
        err = stderr.decode("utf-8", errors="replace")[-2000:]
        raise RuntimeError(f"ffmpeg failed ({proc.returncode}):\n{err}")

    return {
        "png": str(png_path),
        "mp4": str(mp4_path),
        "frames": FRAME_COUNT,
        "fps": FPS,
        "duration_seconds": DURATION_SECONDS,
        "size": [WIDTH, HEIGHT],
        "characters": [c.spec.name for c in CHARACTERS],
        "camera_cuts": [c.name for c in TIMELINE.cuts],
        "quality": report.to_dict(),
    }


def main() -> None:
    result = render_demo()
    print("Advanced demo render complete")
    for k, v in result.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()