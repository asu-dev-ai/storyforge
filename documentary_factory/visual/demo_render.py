"""Render a deterministic demo PNG and MP4 using the visual package.

Output:
  documentary_factory/visual/demo_output/demo_frame.png
  documentary_factory/visual/demo_output/demo.mp4

Run:
  python -m documentary_factory.visual.demo_render
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import skia

try:
    from .backgrounds import draw_office
    from .characters import Character, CharacterExpression, CharacterPose, CharacterSpec
    from .infographics import BarChart, LabelBox
    from .motion import Camera, apply_camera, ease_in_out, fade_alpha
    from .palette import Palette, hex_color
    from .primitives import Canvas
    from .quality import analyze_frame
except ImportError:  # Allows `python documentary_factory/visual/demo_render.py`
    from documentary_factory.visual.backgrounds import draw_office
    from documentary_factory.visual.characters import Character, CharacterExpression, CharacterPose, CharacterSpec
    from documentary_factory.visual.infographics import BarChart, LabelBox
    from documentary_factory.visual.motion import Camera, apply_camera, ease_in_out, fade_alpha
    from documentary_factory.visual.palette import Palette, hex_color
    from documentary_factory.visual.primitives import Canvas
    from documentary_factory.visual.quality import analyze_frame


WIDTH = 1280
HEIGHT = 720
FPS = 30
DURATION_SECONDS = 3.0
FRAME_COUNT = int(FPS * DURATION_SECONDS)


def build_scene(frame_idx: int) -> Canvas:
    t = frame_idx / FPS
    progress = frame_idx / max(1, FRAME_COUNT - 1)
    pal = Palette.documentary()

    # Camera moves slightly for parallax/cinematic feel.
    cam_start = Camera(x=0, y=0, zoom=1.0)
    cam_end = Camera(x=60, y=-10, zoom=1.04)
    cam = cam_end.transformed(ease_in_out(progress), start=cam_start)

    canvas = Canvas(WIDTH, HEIGHT, pal.background)

    # Background with parallax driven by camera.
    canvas.save()
    apply_camera(canvas, Camera(x=cam.x * 0.25, y=cam.y * 0.25, zoom=1.0))
    draw_office(canvas, t=t, palette=pal, camera_x=cam.x, camera_y=cam.y)
    canvas.restore()

    # Midground/characters layer follows camera more strongly.
    canvas.save()
    apply_camera(canvas, cam)

    # Ground shadow strip for depth
    canvas.round_rect(0, 560, WIDTH, 120, 0, hex_color("#000000", alpha=0.03))

    char_a = Character(
        CharacterSpec(
            skin=hex_color("#E2B08C"),
            hair=hex_color("#2E2A2A"),
            shirt=hex_color("#2E6F95"),
            pants=hex_color("#455A64"),
            accessory_type="glasses",
            clothing_detail="collar",
            hair_style="short",
            scale=1.0,
        )
    )
    char_b = Character(
        CharacterSpec(
            skin=hex_color("#D79C7B"),
            hair=hex_color("#5A3825"),
            shirt=hex_color("#D97745"),
            pants=hex_color("#37474F"),
            accessory_type="badge",
            clothing_detail="jacket",
            hair_style="bun",
            scale=0.98,
        )
    )

    # Character A walks/presents slightly.
    walk_phase = (t * 0.8) % 1.0
    pose_a = CharacterPose.from_name("walking", phase=walk_phase)
    if progress > 0.55:
        pose_a = CharacterPose.from_name("presenting")
    expr_a = CharacterExpression.from_name("happy" if progress > 0.3 else "neutral")
    char_a.draw(canvas, x=430 + progress * 20, y=430, pose=pose_a, expression=expr_a, facing=1)

    # Character B stands/listens.
    pose_b = CharacterPose.from_name("standing")
    pose_b.head_tilt = 4 * math.sin(t * 1.5)
    expr_b = CharacterExpression.from_name("neutral" if progress < 0.7 else "happy")
    char_b.draw(canvas, x=760, y=435, pose=pose_b, expression=expr_b, facing=-1)

    # Foreground desk overlay element for parallax depth.
    canvas.round_rect(520, 520, 260, 18, 8, hex_color("#7A4A21", alpha=0.95))
    canvas.restore()

    # Screen-space infographic overlay (not affected by world camera).
    overlay_alpha = fade_alpha(t, fade_in=0.4, fade_out=0.4, duration=DURATION_SECONDS)
    chart = BarChart(
        title="Production Metrics",
        labels=["Plan", "Write", "Edit", "Ship"],
        values=[30, 55, 75, 90],
        bar_color=pal.primary,
        text_color=pal.text,
    )
    # Draw overlay with alpha by drawing onto temp canvas and blending.
    overlay = Canvas(WIDTH, HEIGHT, skia.Color4f(0, 0, 0, 0))
    chart.draw(overlay, 70, 60, 420, 260, progress=ease_in_out(min(1.0, progress * 1.2)), palette=pal)
    label = LabelBox("Deterministic visual module demo", color=hex_color("#FFF9F0", alpha=0.95), text_color=pal.text)
    label.draw(overlay, 70, 340, padding=12, size=24)
    overlay_img = overlay.to_image()
    paint = skia.Paint(Alphaf=float(overlay_alpha))
    canvas.canvas.drawImage(overlay_img, 0, 0, skia.SamplingOptions(), paint)

    # Small timestamp/title for debugging determinism (fixed).
    canvas.text(f"t={t:0.2f}s  frame={frame_idx}", 960, 690, hex_color("#334155"), size=22)

    return canvas


def render_demo(output_dir: Path | None = None) -> dict:
    out = output_dir or Path(__file__).resolve().parent / "demo_output"
    out.mkdir(parents=True, exist_ok=True)
    png_path = out / "demo_frame.png"
    mp4_path = out / "demo.mp4"

    # Pick a representative frame for PNG.
    png_frame_idx = 45  # 1.5s
    png_canvas = build_scene(png_frame_idx)
    png_canvas.save_png(png_path)

    # Quality check on the PNG frame.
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
        stdout, stderr = proc.communicate(timeout=120)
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
        "size": [WIDTH, HEIGHT],
        "quality": report.to_dict(),
    }


def main() -> None:
    result = render_demo()
    print("Demo render complete")
    for k, v in result.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
