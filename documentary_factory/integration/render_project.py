"""Minimal end-to-end model-free project renderer.

Reads a documentary_factory project JSON, validates it, renders each scene to an
MP4 segment using documentary_factory.visual (Skia) + ffmpeg, concatenates
segments, and writes a QA report JSON.

No generative models are used.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path
from typing import Any

import skia

from documentary_factory.core.project import Project
from documentary_factory.core.validate import load_json, validate_project
from documentary_factory.visual import (
    BarChart,
    Camera,
    Canvas,
    Character,
    CharacterExpression,
    CharacterPose,
    LabelBox,
    Palette,
    analyze_frame,
    apply_camera,
    ease_in_out,
)
from documentary_factory.visual.characters import CharacterSpec
from documentary_factory.visual.motion import fade_alpha
from documentary_factory.visual.backgrounds import (
    draw_city,
    draw_infographic_background,
    draw_landscape,
    draw_office,
)
from documentary_factory.visual.palette import hex_color


DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
DEFAULT_FPS = 30


def _resolve_path(base: Path, value: str | Path) -> Path:
    p = Path(value)
    return p if p.is_absolute() else (base / p).resolve()


def _get_render_settings(project: Project) -> dict[str, Any]:
    settings = dict(project.render_style_or_settings() if False else {})
    # Project may carry render_settings; also allow visual_style width/height/fps.
    settings = {}
    settings.update(getattr(project, "render_settings", {}) or {})
    vs = getattr(project, "visual_style", {}) or {}
    if isinstance(vs, dict):
        for k in ("width", "height", "fps", "palette"):
            if k in vs and k not in settings:
                settings[k] = vs[k]
    settings.setdefault("width", DEFAULT_WIDTH)
    settings.setdefault("height", DEFAULT_HEIGHT)
    settings.setdefault("fps", DEFAULT_FPS)
    settings.setdefault("crf", 18)
    settings.setdefault("preset", "veryfast")
    return settings


def _pick_background(name: str):
    n = (name or "").lower()
    if "office" in n:
        return draw_office
    if "city" in n or "street" in n or "night" in n:
        return draw_city
    if "landscape" in n or "outdoor" in n:
        return draw_landscape
    if "infographic" in n or "chart" in n or "metric" in n:
        return draw_infographic_background
    return draw_office


def _pose_from_name(name: str, t: float) -> CharacterPose:
    n = (name or "standing").lower()
    if n in {"idle", "standing", "walking", "sitting", "presenting", "pointing"}:
        phase = (t * 0.8) % 1.0
        return CharacterPose.from_name(n, phase=phase)  # type: ignore[arg-type]
    return CharacterPose.from_name("standing")


def _expr_from_name(name: str) -> CharacterExpression:
    n = (name or "neutral").lower()
    if n in {"neutral", "happy", "serious", "surprised", "sad"}:
        return CharacterExpression.from_name(n)  # type: ignore[arg-type]
    return CharacterExpression.from_name("neutral")


def _char_spec(char: dict[str, Any], idx: int) -> CharacterSpec:
    # Deterministic simple variety by index/role.
    shirts = ["#2E6F95", "#D97745", "#5E8B5A", "#7A4EAB"]
    hairs = ["#2E2A2A", "#5A3825", "#3B2F2F", "#1F2933"]
    return CharacterSpec(
        skin=hex_color(str(char.get("skin", "#E0AC8E"))),
        hair=hex_color(str(char.get("hair", hairs[idx % len(hairs)]))),
        shirt=hex_color(str(char.get("shirt", shirts[idx % len(shirts)]))),
        pants=hex_color(str(char.get("pants", "#394B59"))),
        accessory_type=str(char.get("accessory_type", "none" if idx else "glasses")),  # type: ignore[arg-type]
        clothing_detail=str(char.get("clothing_detail", "collar" if idx == 0 else "plain")),  # type: ignore[arg-type]
        hair_style=str(char.get("hair_style", "short" if idx % 2 == 0 else "bun")),  # type: ignore[arg-type]
        scale=float(char.get("scale", 1.0)),
    )


def _camera_for_scene(scene: Any, progress: float) -> Camera:
    cam_data = scene.camera if isinstance(scene.camera, dict) else {}
    start_d = cam_data.get("start", {}) if isinstance(cam_data, dict) else {}
    end_d = cam_data.get("end", cam_data) if isinstance(cam_data, dict) else {}
    start = Camera(
        x=float(start_d.get("x", 0.0)),
        y=float(start_d.get("y", 0.0)),
        zoom=float(start_d.get("zoom", 1.0)),
    )
    end = Camera(
        x=float(end_d.get("x", start.x)),
        y=float(end_d.get("y", start.y)),
        zoom=float(end_d.get("zoom", start.zoom)),
    )
    return end.transformed(ease_in_out(progress), start=start)


def _draw_objects(canvas: Canvas, scene: Any, t: float, progress: float, pal: Palette) -> None:
    for obj in scene.objects or []:
        if not isinstance(obj, dict):
            continue
        otype = str(obj.get("type", "")).lower()
        if otype == "label":
            label = LabelBox(
                str(obj.get("text", "")),
                color=hex_color(str(obj.get("color", "#FFF9F0")), alpha=float(obj.get("alpha", 0.95))),
                text_color=pal.text,
            )
            label.draw(canvas, float(obj.get("x", 60)), float(obj.get("y", 60)), padding=float(obj.get("padding", 12)), size=float(obj.get("size", 24)))
        elif otype == "bar_chart":
            chart = BarChart(
                title=str(obj.get("title", "Chart")),
                labels=[str(x) for x in obj.get("labels", [])],
                values=[float(x) for x in obj.get("values", [])],
                bar_color=pal.primary,
                text_color=pal.text,
            )
            chart.draw(
                canvas,
                float(obj.get("x", 70)),
                float(obj.get("y", 70)),
                float(obj.get("w", 420)),
                float(obj.get("h", 260)),
                progress=ease_in_out(min(1.0, progress * 1.2)),
                palette=pal,
            )


def render_scene_frame(scene: Any, frame_idx: int, fps: int, width: int, height: int, pal: Palette) -> Canvas:
    t = frame_idx / max(1, fps)
    duration = max(1e-6, float(scene.duration_s))
    progress = min(1.0, max(0.0, t / duration))
    cam = _camera_for_scene(scene, progress)

    canvas = Canvas(width, height, pal.background)
    bg_name = scene.background or scene.environment or "office"
    bg_draw = _pick_background(bg_name)

    # Background parallax layer
    canvas.save()
    apply_camera(canvas, Camera(x=cam.x * 0.25, y=cam.y * 0.25, zoom=1.0))
    try:
        bg_draw(canvas, t=t, palette=pal, camera_x=cam.x, camera_y=cam.y)
    except TypeError:
        bg_draw(canvas, t=t, palette=pal)
    canvas.restore()

    # Character/world layer
    canvas.save()
    apply_camera(canvas, cam)
    if (scene.background or scene.environment or "").lower() == "office" or bg_draw is draw_office:
        canvas.round_rect(0, height - 160, width, 160, 0, hex_color("#000000", alpha=0.03))
    for idx, char in enumerate(scene.characters or []):
        if not isinstance(char, dict):
            continue
        spec = _char_spec(char, idx)
        character = Character(spec)
        pose = _pose_from_name(str(char.get("pose", "standing")), t)
        expr = _expr_from_name(str(char.get("expression", "neutral")))
        x = float(char.get("x", 300 + idx * 180))
        y = float(char.get("y", 430))
        facing = int(char.get("facing", 1))
        character.draw(canvas, x=x, y=y, pose=pose, expression=expr, facing=facing)
    canvas.restore()

    # Screen-space overlay objects with fade
    overlay_alpha = fade_alpha(t, fade_in=0.35, fade_out=0.35, duration=duration)
    overlay = Canvas(width, height, skia.Color4f(0, 0, 0, 0))
    _draw_objects(overlay, scene, t, progress, pal)
    overlay_img = overlay.to_image()
    paint = skia.Paint(Alphaf=float(overlay_alpha))
    canvas.canvas.drawImage(overlay_img, 0, 0, skia.SamplingOptions(), paint)

    # Narration subtitle (simple, deterministic)
    narration = (scene.narration or "").strip()
    if narration:
        max_chars = 72
        text = narration if len(narration) <= max_chars else narration[: max_chars - 3] + "..."
        box = LabelBox(text, color=hex_color("#101820", alpha=0.72), text_color=hex_color("#F5F7FA"))
        box.draw(canvas, 60, height - 78, padding=10, size=22)

    canvas.text(f"{scene.scene_id}  t={t:0.2f}s", width - 260, height - 18, hex_color("#334155"), size=18)
    return canvas


def _ffmpeg_segment_cmd(mp4_path: Path, width: int, height: int, fps: int, crf: int, preset: str) -> list[str]:
    return [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{width}x{height}", "-pix_fmt", "rgba", "-r", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf), "-preset", str(preset),
        str(mp4_path),
    ]


def render_scene_segment(scene: Any, out_path: Path, width: int, height: int, fps: int, crf: int, preset: str, pal: Palette) -> dict[str, Any]:
    frame_count = max(1, int(round(float(scene.duration_s) * fps)))
    cmd = _ffmpeg_segment_cmd(out_path, width, height, fps, crf, preset)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    qa_samples: list[dict[str, Any]] = []
    sample_every = max(1, fps // 2)  # ~2 samples/sec
    t0 = time.perf_counter()
    try:
        assert proc.stdin is not None
        for i in range(frame_count):
            frame = render_scene_frame(scene, i, fps, width, height, pal)
            if i % sample_every == 0 or i == frame_count - 1:
                qa_samples.append({"frame": i, **analyze_frame(frame).to_dict()})
            proc.stdin.write(frame.to_numpy_rgba().tobytes())
        proc.stdin.close()
        _, stderr = proc.communicate(timeout=300)
    except Exception:
        proc.kill()
        proc.communicate()
        raise
    elapsed = time.perf_counter() - t0
    if proc.returncode != 0:
        err = stderr.decode("utf-8", errors="replace")[-2000:]
        raise RuntimeError(f"ffmpeg failed for {scene.scene_id} ({proc.returncode}):\n{err}")

    warnings: list[str] = []
    for s in qa_samples:
        for w in s.get("warnings", []):
            if w not in warnings:
                warnings.append(w)
    return {
        "scene_id": scene.scene_id,
        "duration_s": float(scene.duration_s),
        "frames": frame_count,
        "fps": fps,
        "segment_path": str(out_path),
        "segment_bytes": out_path.stat().st_size if out_path.exists() else 0,
        "render_seconds": round(elapsed, 3),
        "fps_render_throughput": round(frame_count / elapsed, 3) if elapsed > 0 else None,
        "qa_samples": qa_samples,
        "qa_warnings_union": warnings,
    }


def concatenate_segments(segment_paths: list[Path], out_path: Path, concat_list_path: Path) -> None:
    lines = []
    for p in segment_paths:
        # ffmpeg concat demuxer prefers forward slashes / escaped paths
        p_str = p.resolve().as_posix().replace("'", "'\\''")
        lines.append(f"file '{p_str}'")
    concat_list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list_path),
        "-c", "copy", str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg concat failed ({proc.returncode}):\n{proc.stderr[-2000:]}")


def _ffprobe_metrics(path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration,size,bit_rate",
        "-show_streams", "-of", "json", str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        return {"error": proc.stderr[-1000:]}
    try:
        return json.loads(proc.stdout)
    except Exception as e:
        return {"error": f"ffprobe parse failed: {e}", "raw": proc.stdout[-1000:]}


def render_project(project_path: str | Path, output_dir: str | Path, report_path: str | Path | None = None) -> dict[str, Any]:
    project_path = Path(project_path).resolve()
    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = Path(report_path).resolve() if report_path else (out_dir / "factory_demo_report.json")

    data = load_json(project_path)
    errors = validate_project(data)
    if errors:
        raise ValueError("Project validation failed: " + "; ".join(errors))
    project = Project.from_dict(data)

    settings = _get_render_settings(project)
    width = int(settings.get("width", DEFAULT_WIDTH))
    height = int(settings.get("height", DEFAULT_HEIGHT))
    fps = int(settings.get("fps", DEFAULT_FPS))
    crf = int(settings.get("crf", 18))
    preset = str(settings.get("preset", "veryfast"))
    pal = Palette.documentary()

    scenes = project.all_scenes()
    if not scenes:
        raise ValueError("Project contains no scenes")

    segment_paths: list[Path] = []
    scene_reports: list[dict[str, Any]] = []
    total_t0 = time.perf_counter()
    for i, scene in enumerate(scenes):
        seg_path = out_dir / f"_segment_{i:02d}_{scene.scene_id}.mp4"
        scene_report = render_scene_segment(scene, seg_path, width, height, fps, crf, preset, pal)
        scene_reports.append(scene_report)
        segment_paths.append(seg_path)

    final_path = out_dir / "factory_demo.mp4"
    concat_list_path = out_dir / "_concat_list.txt"
    concatenate_segments(segment_paths, final_path, concat_list_path)
    total_elapsed = time.perf_counter() - total_t0

    probe = _ffprobe_metrics(final_path)
    total_duration = sum(float(s.duration_s) for s in scenes)
    total_frames = sum(int(r["frames"]) for r in scene_reports)

    report = {
        "project_path": str(project_path),
        "project_id": project.project_id,
        "title": project.title,
        "model_free": True,
        "output_video": str(final_path),
        "output_report": str(report_path),
        "render_settings": {"width": width, "height": height, "fps": fps, "crf": crf, "preset": preset},
        "scene_count": len(scenes),
        "total_duration_s": round(total_duration, 3),
        "total_frames": total_frames,
        "total_render_seconds": round(total_elapsed, 3),
        "overall_fps_throughput": round(total_frames / total_elapsed, 3) if total_elapsed > 0 else None,
        "scene_reports": scene_reports,
        "ffprobe": probe,
        "artifacts": {
            "segments": [str(p) for p in segment_paths],
            "concat_list": str(concat_list_path),
        },
    }

    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render a documentary_factory project to MP4 + QA report.")
    parser.add_argument("--project", required=True, help="Path to project JSON")
    parser.add_argument("--output-dir", required=True, help="Output directory")
    parser.add_argument("--report", default=None, help="Optional report JSON path")
    args = parser.parse_args(argv)

    report = render_project(args.project, args.output_dir, args.report)
    print(json.dumps({
        "project_id": report["project_id"],
        "output_video": report["output_video"],
        "output_report": report["output_report"],
        "scene_count": report["scene_count"],
        "total_duration_s": report["total_duration_s"],
        "total_render_seconds": report["total_render_seconds"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
