"""Render a deterministic mesh-deformation demo.

Output:
  documentary_factory/visual/demo_output/mesh_demo.mp4
  documentary_factory/visual/demo_output/mesh_demo.png

Run:
  python -m documentary_factory.visual.demo_mesh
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
except ImportError:  # Allows direct script execution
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
DURATION_SECONDS = 4.0
FRAME_COUNT = int(FPS * DURATION_SECONDS)


def _mesh_char(**kwargs) -> Character:
    spec = CharacterSpec(render_mode="mesh", **kwargs)
    return Character(spec)


CHARACTERS = [
    _mesh_char(
        name="MeshA",
        skin=hex_color("#E2B08C"),
        hair=hex_color("#2E2A2A"),
        shirt=hex_color("#2E6F95"),
        pants=hex_color("#455A64"),
        accessory_type="glasses",
        clothing_detail="collar",
        hair_style="short",
        scale=1.05,
    ),
    _mesh_char(
        name="MeshB",
        skin=hex_color("#D79C7B"),
        hair=hex_color("#5A3825"),
        shirt=hex_color("#D97745"),
        pants=hex_color("#37474F"),
        accessory_type="badge",
        clothing_detail="jacket",
        hair_style="bun",
        scale=1.0,
    ),
]


def build_scene(frame_idx: int) -> Canvas:
    t = frame_idx / FPS
    progress = frame_idx / max(1, FRAME_COUNT - 1)
    pal = Palette.documentary()

    cam = Camera(x=40 * ease_in_out(progress), y=-6 * math.sin(progress * math.pi), zoom=1.0 + 0.03 * progress)
    canvas = Canvas(WIDTH, HEIGHT, pal.background)

    canvas.save()
    apply_camera(canvas, Camera(x=cam.x * 0.25, y=cam.y * 0.25, zoom=1.0))
    draw_office(canvas, t=t, palette=pal, camera_x=cam.x, camera_y=cam.y)
    canvas.restore()

    canvas.save()
    apply_camera(canvas, cam)
    canvas.round_rect(0, 560, WIDTH, 120, 0, hex_color("#000000", alpha=0.03))

    # Character A: walk -> point -> talk, showing mesh-deformed limbs/torso/head.
    if t < 1.4:
        pose_a = CharacterPose.from_name("walking", phase=(t * 0.9) % 1.0)
        expr_a = CharacterExpression.from_name("neutral")
    elif t < 2.6:
        pose_a = CharacterPose.from_name("pointing")
        # Add extra joint motion to emphasize mesh deformation at shoulder/elbow/spine.
        pose_a.joints["shoulder_r"].rotation = -95 + math.sin(t * 4.0) * 10
        pose_a.joints["elbow_r"].rotation = -10 + math.sin(t * 4.0 + 0.5) * 8
        pose_a.joints["spine"].rotation = 4 + math.sin(t * 2.5) * 2
        pose_a.joints["neck"].rotation = 5 + math.sin(t * 3.0) * 2
        pose_a._sync_legacy_from_joints()
        expr_a = CharacterExpression.from_name("talking")
    else:
        pose_a = CharacterPose.from_name("talk", t=t * 1.2)
        pose_a.joints["spine"].rotation += math.sin(t * 2.0) * 1.5
        pose_a._sync_legacy_from_joints()
        expr_a = CharacterExpression.from_name("happy")
    CHARACTERS[0].draw(canvas, x=420 + 30 * ease_in_out(min(1.0, t / 1.4)), y=430, pose=pose_a, expression=expr_a, facing=1)

    # Character B: idle/listen -> celebrate, showing mesh deformation.
    if t < 2.2:
        pose_b = CharacterPose.from_name("idle", phase=t * 0.8)
        pose_b.joints["neck"].rotation = 3 * math.sin(t * 1.8)
        pose_b._sync_legacy_from_joints()
        expr_b = CharacterExpression.from_name("neutral" if t < 1.2 else "happy")
    else:
        pose_b = CharacterPose.from_name("celebrate", t=t * 1.1)
        expr_b = CharacterExpression.from_name("happy")
    CHARACTERS[1].draw(canvas, x=760, y=435, pose=pose_b, expression=expr_b, facing=-1)

    canvas.restore()

    # Overlay
    overlay = Canvas(WIDTH, HEIGHT, skia.Color4f(0, 0, 0, 0))
    alpha = fade_alpha(t, fade_in=0.3, fade_out=0.4, duration=DURATION_SECONDS)
    LabelBox(
        "2D LBS mesh deformation demo (model-free)",
        color=hex_color("#FFF9F0", alpha=0.95),
        text_color=pal.text,
    ).draw(overlay, 52, 48, padding=12, size=28)
    LabelBox(
        "Deformable head / torso / limbs, bone-driven pose",
        color=hex_color("#FFFFFF", alpha=0.88),
        text_color=pal.muted,
    ).draw(overlay, 52, 102, padding=10, size=22)
    chart = BarChart(
        title="Mesh Rig",
        labels=["Bind", "Skin", "Pose", "Draw"],
        values=[100, 100, 100, 100],
        bar_color=pal.primary,
        text_color=pal.text,
    )
    chart.draw(overlay, 52, 150, 320, 200, progress=ease_in_out(min(1.0, progress * 1.4)), palette=pal)
    overlay_img = overlay.to_image()
    canvas.canvas.drawImage(overlay_img, 0, 0, skia.SamplingOptions(), skia.Paint(Alphaf=float(alpha)))

    canvas.text(f"t={t:0.2f}s  frame={frame_idx}", 960, 690, hex_color("#334155"), size=22)
    return canvas


def render_demo(output_dir: Path | None = None) -> dict:
    out = output_dir or Path(__file__).resolve().parent / "demo_output"
    out.mkdir(parents=True, exist_ok=True)
    png_path = out / "mesh_demo.png"
    mp4_path = out / "mesh_demo.mp4"

    png_frame_idx = 60  # 2.0s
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
        "quality": report.to_dict(),
    }


def main() -> None:
    result = render_demo()
    print("Mesh demo render complete")
    for k, v in result.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
