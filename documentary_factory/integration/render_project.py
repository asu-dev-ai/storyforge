"""Model-free project renderer with transitions, audio/SFX, subtitles, and QA.

Reads a documentary_factory project JSON, validates it, renders each scene to an
MP4 segment using documentary_factory.visual (Skia) + ffmpeg, optionally mixes
narration/SFX/bed audio, generates SRT subtitles, concatenates segments with
fade/cut transitions, and writes a QA report JSON.

No generative models are used.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np
import skia

from documentary_factory.core.project import Project
from documentary_factory.core.validate import load_json, validate_project
from documentary_factory.visual import (
    BarChart,
    Camera,
    Canvas,
    Character,
    LabelBox,
    Palette,
    analyze_frame,
    apply_camera,
    ease_in_out,
)
from documentary_factory.visual.backgrounds import (
    draw_city,
    draw_infographic_background,
    draw_landscape,
    draw_office,
)
from documentary_factory.visual.characters import CharacterExpression, CharacterPose, CharacterSpec
from documentary_factory.visual.motion import fade_alpha
from documentary_factory.visual.palette import hex_color

DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
DEFAULT_FPS = 30
AUDIO_SR = 22050


def _resolve_path(base: Path, value: str | Path) -> Path:
    p = Path(value)
    return p if p.is_absolute() else (base / p).resolve()


def _get_render_settings(project: Project) -> dict[str, Any]:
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


def _pick_background(name: str, narration: str = ""):
    combined = f"{name or ''} {narration or ''}".lower()
    if any(k in combined for k in ("city", "street", "urban", "night", "town")):
        return draw_city
    if any(k in combined for k in ("landscape", "outdoor", "green", "forest", "nature", "mountain")):
        return draw_landscape
    if any(k in combined for k in ("infographic", "chart", "graph", "metric", "data", "stats")):
        return draw_infographic_background
    # office / tech / assembly / build / phone / computer / default
    return draw_office


def _scene_tint(scene: Any, idx: int) -> str:
    """Subtle per-scene color tint so each video looks unique."""
    tints = ["#E8F4FD", "#FDF3E7", "#EFF6EE", "#F3EEF8", "#FDF1F1", "#F0F4F0", "#F7F1E3", "#E7F0F7"]
    return tints[idx % len(tints)]


def _pose_from_name(name: str, t: float):
    n = (name or "standing").lower()
    if n in {"idle", "standing", "walking", "sitting", "presenting", "pointing"}:
        phase = (t * 0.8) % 1.0
        return CharacterPose.from_name(n, phase=phase)  # type: ignore[arg-type]
    return CharacterPose.from_name("standing")


def _expr_from_name(name: str):
    n = (name or "neutral").lower()
    if n in {"neutral", "happy", "serious", "surprised", "sad"}:
        return CharacterExpression.from_name(n)  # type: ignore[arg-type]
    return CharacterExpression.from_name("neutral")


def _char_spec(char: dict[str, Any], idx: int) -> CharacterSpec:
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


_CAM_KEN_BURNS = {
    "zoom_in":   {"start_zoom": 1.00, "end_zoom": 1.18, "x": 0.0,  "y": 0.0},
    "zoom_out":  {"start_zoom": 1.18, "end_zoom": 1.00, "x": 0.0,  "y": 0.0},
    "pan_left":  {"start_zoom": 1.12, "end_zoom": 1.00, "x": -90, "y": 0.0},
    "pan_right": {"start_zoom": 1.12, "end_zoom": 1.00, "x":  90, "y": 0.0},
    "orbit":     {"start_zoom": 1.10, "end_zoom": 1.10, "x": -60, "y":  60},
    "zoom_punch":{"start_zoom": 1.00, "end_zoom": 1.00, "x": 0.0,  "y": 0.0, "punch": True},
}

def _shot_camera(scene: Any, shot_index: int, shot_count: int, progress: float) -> Camera:
    """Ken Burns camera for a sub-shot within a scene.

    Each sub-shot gets a slightly different start camera so consecutive shots
    feel like a documentary cutting between angles. Max hold per shot is ~5s.
    """
    cam_data = scene.camera if isinstance(scene.camera, dict) else {}
    cam_type = str(cam_data.get("type", "zoom_in")).lower()
    amount = float(cam_data.get("amount", 0.15))

    kb = _CAM_KEN_BURNS.get(cam_type, _CAM_KEN_BURNS["zoom_in"])

    # per-shot offset so shots differ (documentary multi-angle feel)
    shot_offset_x = (shot_index - (shot_count - 1) / 2.0) * 30.0
    shot_offset_y = (shot_index % 2) * 20.0

    start = Camera(
        x=float(cam_data.get("start_x", kb["x"] + shot_offset_x)),
        y=float(cam_data.get("start_y", kb["y"] + shot_offset_y)),
        zoom=float(cam_data.get("start_zoom", kb["start_zoom"])),
    )
    end = Camera(
        x=float(cam_data.get("end_x", -kb["x"] + shot_offset_x)),
        y=float(cam_data.get("end_y", -kb["y"] + shot_offset_y)),
        zoom=float(cam_data.get("end_zoom", kb["end_zoom"])),
    )

    cam = end.transformed(ease_in_out(progress), start=start)

    # zoom_punch: quick punch at 30% of shot, return by 60%
    if kb.get("punch"):
        punch_progress = progress
        if punch_progress < 0.30:
            # ease into punch
            p = ease_in_out(punch_progress / 0.30)
            cam.zoom = start.zoom + (1.28 - start.zoom) * p
        elif punch_progress < 0.60:
            # ease back out
            p = ease_in_out((punch_progress - 0.30) / 0.30)
            cam.zoom = 1.28 + (start.zoom - 1.28) * p
        else:
            cam.zoom = start.zoom + (end.zoom - start.zoom) * ease_in_out((punch_progress - 0.60) / 0.40)

    return cam


def _subshot_count(duration_s: float) -> int:
    """Number of sub-shots per scene. Max ~5s hold per shot."""
    d = max(1.0, float(duration_s))
    if d <= 15.0:
        return 1
    if d <= 30.0:
        return 2
    return 3


def _shot_index_at(t: float, duration_s: float) -> int:
    count = _subshot_count(duration_s)
    if count <= 1:
        return 0
    shot_dur = duration_s / count
    return min(count - 1, int(t / shot_dur))


def _camera_for_scene(scene: Any, t: float, duration_s: float) -> Camera:
    count = _subshot_count(duration_s)
    shot_idx = _shot_index_at(t, duration_s)
    shot_dur = duration_s / max(1, count)
    shot_progress = min(1.0, max(0.0, (t - shot_idx * shot_dur) / shot_dur))
    return _shot_camera(scene, shot_idx, count, shot_progress)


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


# -------------------------
# Transitions / timing
# -------------------------

def _scene_transition(scene: Any) -> dict[str, Any]:
    t = scene.transitions
    if isinstance(t, dict):
        return dict(t)
    if isinstance(t, str):
        return {"to_next": t}
    return {}


def _transition_to_next(scene: Any, default: str = "fade") -> str:
    tr = _scene_transition(scene)
    val = str(tr.get("to_next") or tr.get("out") or tr.get("type") or default).lower()
    return "fade" if "fade" in val else "cut"


def _transition_duration(scene: Any, default: float = 0.5) -> float:
    tr = _scene_transition(scene)
    try:
        d = float(tr.get("duration_s", tr.get("duration", default)))
    except Exception:
        d = default
    return max(0.0, min(2.0, d))


# -------------------------
# Audio / SFX / subtitles
# -------------------------

def _ensure_wav_silence(path: Path, duration_s: float, sr: int = AUDIO_SR) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = max(1, int(round(duration_s * sr)))
    data = np.zeros((n,), dtype=np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(data.tobytes())
    return path


def _write_wav(path: Path, samples: np.ndarray, sr: int = AUDIO_SR) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    s = np.clip(samples, -1.0, 1.0)
    pcm = (s * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


def _synth_tone(kind: str, duration_s: float, sr: int = AUDIO_SR, freq: float = 440.0, volume: float = 0.2) -> np.ndarray:
    n = max(1, int(round(duration_s * sr)))
    t = np.arange(n, dtype=np.float32) / float(sr)
    kind = (kind or "beep").lower()
    if kind == "whoosh":
        # noise burst with exponential decay and simple band-ish shaping by cumulative smoothing
        noise = np.random.default_rng(0).normal(0.0, 1.0, size=n).astype(np.float32)
        # simple low-pass via moving average
        kernel = np.ones(64, dtype=np.float32) / 64.0
        shaped = np.convolve(noise, kernel, mode="same")
        env = np.exp(-3.5 * t)
        sig = shaped * env
    elif kind == "pop":
        env = np.exp(-18.0 * t)
        sig = np.sin(2 * math.pi * 220.0 * t) * env + 0.4 * np.sin(2 * math.pi * 880.0 * t) * env
    else:  # beep/tone
        env = np.ones_like(t)
        fade = min(int(0.01 * sr), n // 2)
        if fade > 0:
            ramp = np.linspace(0, 1, fade, dtype=np.float32)
            env[:fade] = ramp
            env[-fade:] = ramp[::-1]
        sig = np.sin(2 * math.pi * freq * t) * env
    # normalize
    peak = float(np.max(np.abs(sig))) or 1.0
    return (sig / peak * float(volume)).astype(np.float32)


def _synthesize_voiceover(text: str, output_wav: Path, api_key: str | None,
                          voice_ref: str | None, model: str | None,
                          timeout: int = 60) -> bool:
    """Fish Audio TTS. Falls back gracefully (returns False) on any failure
    so the render never breaks because of TTS."""
    if not text or not text.strip():
        return False
    if not api_key:
        return False
    try:
        import urllib.request, urllib.error
        import json as _json
        body = _json.dumps({
            "text": text.strip(),
            "reference_id": voice_ref or "536d3a5e000945adb7038665781a4aca",
            "model": model or "s2.1-pro-free",
            "format": "wav",
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.fish.audio/v1/tts",
            data=body,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "storyforge-render/1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                data = resp.read()
                output_wav.parent.mkdir(parents=True, exist_ok=True)
                output_wav.write_bytes(data)
                return True
    except Exception:
        pass
    return False


def _scene_narration_audio(scene: Any, project_base: Path) -> Path | None:
    candidates = []
    for key in ("narration_audio", "audio", "voiceover", "narration_wav"):
        v = getattr(scene, key, None) if not isinstance(scene, dict) else scene.get(key)
        if isinstance(v, str) and v.strip():
            candidates.append(v.strip())
    asset_refs = scene.asset_refs if isinstance(scene.asset_refs, dict) else {}
    for key in ("narration_audio", "audio", "voiceover"):
        v = asset_refs.get(key)
        if isinstance(v, str) and v.strip():
            candidates.append(v.strip())
    for c in candidates:
        p = _resolve_path(project_base, c)
        if p.exists() and p.is_file():
            return p
    return None


def _scene_bed_audio(scene: Any, project: Project, project_base: Path) -> Path | None:
    candidates = []
    asset_refs = scene.asset_refs if isinstance(scene.asset_refs, dict) else {}
    for key in ("bed_audio", "music", "background_music"):
        v = asset_refs.get(key)
        if isinstance(v, str) and v.strip():
            candidates.append(v.strip())
    meta = project.metadata if isinstance(project.metadata, dict) else {}
    for key in ("bed_audio", "music", "background_music"):
        v = meta.get(key)
        if isinstance(v, str) and v.strip():
            candidates.append(v.strip())
    for c in candidates:
        p = _resolve_path(project_base, c)
        if p.exists() and p.is_file():
            return p
    return None


def _build_scene_audio(scene: Any, project: Project, project_base: Path, out_wav: Path,
                       tts_api_key: str | None = None,
                       tts_voice_ref: str | None = None,
                       tts_model: str | None = None) -> dict[str, Any]:
    duration = max(0.1, float(scene.duration_s))
    sr = AUDIO_SR
    total = int(round(duration * sr))
    mix = np.zeros((total,), dtype=np.float32)

    narration_path = _scene_narration_audio(scene, project_base)
    used_narration = None

    # Try Fish Audio TTS first when no existing narration file is present
    if narration_path is None and scene.narration and scene.narration.strip():
        tts_wav = out_wav.with_suffix(".tts.wav")
        tts_ok = _synthesize_voiceover(
            scene.narration, tts_wav, tts_api_key, tts_voice_ref, tts_model,
        )
        if tts_ok and tts_wav.exists():
            narration_path = tts_wav

    if narration_path is not None:
        used_narration = str(narration_path)
        # decode to wav via ffmpeg
        tmp_narr = out_wav.with_suffix(".narr.wav")
        cmd = ["ffmpeg", "-y", "-i", str(narration_path), "-ac", "1", "-ar", str(sr), "-t", f"{duration:.3f}", str(tmp_narr)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode == 0 and tmp_narr.exists():
            with wave.open(str(tmp_narr), "rb") as wf:
                n = wf.getnframes()
                pcm = np.frombuffer(wf.readframes(n), dtype=np.int16).astype(np.float32) / 32767.0
            if pcm.shape[0] < total:
                pcm = np.pad(pcm, (0, total - pcm.shape[0]))
            mix[:total] += pcm[:total] * 0.9
            try:
                tmp_narr.unlink()
            except Exception:
                pass
        else:
            used_narration = None

    # Fallback: synthesized narration tone if no audio source at all
    if used_narration is None and scene.narration and scene.narration.strip():
        # synthesize a speaking-like tone (warm voice approximation)
        t = np.arange(total, dtype=np.float32) / float(sr)
        base = 165.0  # warm male-ish base
        vib = np.sin(2 * math.pi * 5.5 * t) * 0.02
        sig = (np.sin(2 * math.pi * base * t) +
               0.5 * np.sin(2 * math.pi * base * 2 * t) +
               0.25 * np.sin(2 * math.pi * base * 3 * t)) * (1.0 + vib)
        env = np.ones_like(t)
        fade = int(0.15 * sr)
        if fade > 0:
            ramp = np.linspace(0, 1, fade, dtype=np.float32)
            env[:fade] = ramp
            env[-fade:] = ramp[::-1]
        sig = sig * env * 0.35
        mix[:total] += sig
        used_narration = "<synthesized>"


    # SFX cues
    sfx_events = []
    for cue in scene.sfx_cues or []:
        if isinstance(cue, dict):
            kind = str(cue.get("type") or cue.get("name") or "beep").lower()
            try:
                t = float(cue.get("t", cue.get("time", cue.get("at", 0.0))))
            except Exception:
                t = 0.0
            dur = float(cue.get("duration_s", 0.25 if kind != "whoosh" else 0.5))
            freq = float(cue.get("freq", 660.0 if kind != "pop" else 220.0))
            vol = float(cue.get("volume", 0.18))
        elif isinstance(cue, str):
            kind, t, dur, freq, vol = cue.lower(), 0.0, 0.25, 660.0, 0.18
        else:
            continue
        t = max(0.0, min(duration, t))
        dur = max(0.05, min(2.0, dur))
        sig = _synth_tone(kind, dur, sr=sr, freq=freq, volume=vol)
        start = int(round(t * sr))
        end = min(total, start + sig.shape[0])
        if end > start:
            mix[start:end] += sig[: end - start]
            sfx_events.append({"type": kind, "t": round(t, 3), "duration_s": round(dur, 3)})

    # optional bed
    bed_path = _scene_bed_audio(scene, project, project_base)
    used_bed = None
    if bed_path is not None:
        tmp_bed = out_wav.with_suffix(".bed.wav")
        cmd = ["ffmpeg", "-y", "-i", str(bed_path), "-ac", "1", "-ar", str(sr), "-t", f"{duration:.3f}", str(tmp_bed)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode == 0 and tmp_bed.exists():
            with wave.open(str(tmp_bed), "rb") as wf:
                n = wf.getnframes()
                pcm = np.frombuffer(wf.readframes(n), dtype=np.int16).astype(np.float32) / 32767.0
            if pcm.shape[0] < total:
                pcm = np.pad(pcm, (0, total - pcm.shape[0]))
            mix[:total] += pcm[:total] * 0.12
            used_bed = str(bed_path)
            try:
                tmp_bed.unlink()
            except Exception:
                pass

    # normalize if clipping
    peak = float(np.max(np.abs(mix))) if mix.size else 0.0
    if peak > 1.0:
        mix = mix / peak * 0.98
    _write_wav(out_wav, mix, sr=sr)
    return {
        "audio_path": str(out_wav),
        "narration_audio": used_narration,
        "bed_audio": used_bed,
        "sfx_events": sfx_events,
        "duration_s": duration,
    }


def _split_narration(text: str, max_chars: int = 72) -> list[str]:
    text = " ".join((text or "").strip().split())
    if not text:
        return []
    words = text.split(" ")
    chunks: list[str] = []
    cur = ""
    for w in words:
        candidate = (cur + " " + w).strip()
        if len(candidate) <= max_chars:
            cur = candidate
        else:
            if cur:
                chunks.append(cur)
            if len(w) > max_chars:
                for i in range(0, len(w), max_chars):
                    chunks.append(w[i:i + max_chars])
                cur = ""
            else:
                cur = w
    if cur:
        chunks.append(cur)
    return chunks


def _fmt_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    h = ms_total // 3600000
    m = (ms_total % 3600000) // 60000
    s = (ms_total % 60000) // 1000
    ms = ms_total % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _write_srt(scenes: list[Any], out_path: Path) -> dict[str, Any]:
    entries = []
    t0 = 0.0
    idx = 1
    for scene in scenes:
        dur = max(0.1, float(scene.duration_s))
        chunks = _split_narration(scene.narration or "")
        if not chunks:
            chunks = [f"[{scene.scene_id}]"]
        chunk_dur = dur / len(chunks)
        for i, chunk in enumerate(chunks):
            start = t0 + i * chunk_dur
            end = t0 + dur if i == len(chunks) - 1 else t0 + (i + 1) * chunk_dur
            # avoid zero-length
            if end <= start:
                end = start + 0.2
            entries.append({"index": idx, "start": start, "end": end, "text": chunk})
            idx += 1
        t0 += dur

    lines = []
    for e in entries:
        lines.append(str(e["index"]))
        lines.append(f"{_fmt_srt_time(e['start'])} --> {_fmt_srt_time(e['end'])}")
        lines.append(e["text"])
        lines.append("")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return {"srt_path": str(out_path), "entry_count": len(entries), "total_duration_s": round(t0, 3)}


# -------------------------
# Rendering
# -------------------------

def render_scene_frame(scene: Any, frame_idx: int, fps: int, width: int, height: int, pal: Palette) -> Canvas:
    t = frame_idx / max(1, fps)
    duration = max(1e-6, float(scene.duration_s))
    progress = min(1.0, max(0.0, t / duration))
    cam = _camera_for_scene(scene, t, duration)

    canvas = Canvas(width, height, pal.background)
    bg_name = scene.background or scene.environment or "office"
    narration = (scene.narration or "").strip()
    bg_draw = _pick_background(bg_name, narration)
    tint = _scene_tint(scene, getattr(scene, "_scene_index", 0))

    canvas.save()
    apply_camera(canvas, Camera(x=cam.x * 0.25, y=cam.y * 0.25, zoom=1.0))
    try:
        bg_draw(canvas, t=t, palette=pal, camera_x=cam.x, camera_y=cam.y)
    except TypeError:
        bg_draw(canvas, t=t, palette=pal)
    # subtle per-scene tint overlay for visual uniqueness
    if tint:
        canvas.round_rect(0, 0, width, height, 0, hex_color(tint, alpha=0.18))
    canvas.restore()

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

    overlay_alpha = fade_alpha(t, fade_in=0.35, fade_out=0.35, duration=duration)
    overlay = Canvas(width, height, skia.Color4f(0, 0, 0, 0))
    _draw_objects(overlay, scene, t, progress, pal)
    overlay_img = overlay.to_image()
    paint = skia.Paint(Alphaf=float(overlay_alpha))
    canvas.canvas.drawImage(overlay_img, 0, 0, skia.SamplingOptions(), paint)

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
    # ffmpeg stderr goes to a file (not a pipe) so a chatty encoder can never
    # deadlock our stdin frame-writes, and so we avoid communicate() after
    # closing stdin (which raises ValueError: flush of closed file on Linux).
    ffmpeg_log = out_path.with_suffix(".ffmpeg.log")
    with open(ffmpeg_log, "wb") as err_f:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err_f)
        qa_samples: list[dict[str, Any]] = []
        sample_every = max(1, fps // 2)
        t0 = time.perf_counter()
        try:
            assert proc.stdin is not None
            for i in range(frame_count):
                frame = render_scene_frame(scene, i, fps, width, height, pal)
                if i % sample_every == 0 or i == frame_count - 1:
                    qa_samples.append({"frame": i, **analyze_frame(frame).to_dict()})
                proc.stdin.write(frame.to_numpy_rgba().tobytes())
            proc.stdin.close()
            proc.wait(timeout=300)
        except Exception:
            proc.kill()
            proc.wait()
            raise
    elapsed = time.perf_counter() - t0
    if proc.returncode != 0:
        try:
            err = ffmpeg_log.read_text(encoding="utf-8", errors="replace")[-2000:]
        except OSError:
            err = "<ffmpeg log unavailable>"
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


def _mux_audio(video_path: Path, audio_path: Path, out_path: Path) -> None:
    cmd = [
        "ffmpeg", "-y", "-i", str(video_path), "-i", str(audio_path),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg mux failed ({proc.returncode}):\n{proc.stderr[-2000:]}")


def _concat_cut(segment_paths: list[Path], out_path: Path, concat_list_path: Path) -> None:
    lines = []
    for p in segment_paths:
        p_str = p.resolve().as_posix().replace("'", "'\\''")
        lines.append(f"file '{p_str}'")
    concat_list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list_path),
        "-c", "copy", str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg concat failed ({proc.returncode}):\n{proc.stderr[-2000:]}")


def _concat_with_transitions(segment_paths: list[Path], scenes: list[Any], out_path: Path) -> None:
    """Concatenate with xfade for fade transitions, cut otherwise."""
    if not segment_paths:
        raise ValueError("No segments to concatenate")
    if len(segment_paths) == 1:
        shutil.copyfile(segment_paths[0], out_path)
        return

    transitions = []
    for i in range(len(segment_paths) - 1):
        tr = _transition_to_next(scenes[i], default="cut")
        dur = _transition_duration(scenes[i], default=0.5)
        transitions.append((tr, dur))

    if all(tr == "cut" for tr, _ in transitions):
        concat_list = out_path.with_name(out_path.stem + "_concat_list.txt")
        _concat_cut(segment_paths, out_path, concat_list)
        return

    # Build xfade filter graph
    cmd = ["ffmpeg", "-y"]
    for p in segment_paths:
        cmd += ["-i", str(p)]
    n = len(segment_paths)
    # video chain
    v_filters = []
    a_filters = []
    # ensure all inputs have audio; if not, generate silence - we mux audio into segments earlier, so they should.
    # build labels
    cur_v = "[0:v]"
    cur_a = "[0:a]"
    offset = 0.0
    for i in range(n - 1):
        tr, dur = transitions[i]
        dur = max(0.1, min(2.0, dur)) if tr == "fade" else 0.0
        next_v = f"[v{i+1}]"
        next_a = f"[a{i+1}]"
        seg_dur = float(scenes[i].duration_s)
        # xfade offset is time in output timeline where transition starts
        if tr == "fade":
            off = max(0.0, offset + seg_dur - dur)
            v_filters.append(f"{cur_v}[{i+1}:v]xfade=transition=fade:duration={dur:.3f}:offset={off:.3f}{next_v}")
            a_filters.append(f"{cur_a}[{i+1}:a]acrossfade=d={dur:.3f}:c1=tri:c2=tri{next_a}")
            offset = off
        else:
            # cut - use concat filter pairwise by making zero-duration impossible; instead use xfade with 0 duration not supported.
            # fallback: chain through concat filter later. Easier: treat cut as very short fade? No. We'll use concat for all-cut.
            # For mixed, implement with filter concat segments: easier to use xfade with duration=0.001? ffmpeg allows small; better use fade=0.02.
            off = max(0.0, offset + seg_dur - 0.02)
            v_filters.append(f"{cur_v}[{i+1}:v]xfade=transition=fade:duration=0.02:offset={off:.3f}{next_v}")
            a_filters.append(f"{cur_a}[{i+1}:a]acrossfade=d=0.02:c1=tri:c2=tri{next_a}")
            offset = off
        cur_v, cur_a = next_v, next_a

    filter_complex = ";".join(v_filters + a_filters)
    cmd += [
        "-filter_complex", filter_complex,
        "-map", cur_v, "-map", cur_a,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "veryfast",
        "-c:a", "aac", "-b:a", "128k",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        # fallback to cut concat
        concat_list = out_path.with_name(out_path.stem + "_concat_list.txt")
        _concat_cut(segment_paths, out_path, concat_list)
        return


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


# -------------------------
# QA gates
# -------------------------

def _qa_video(path: Path, expected_duration: float, expected_w: int, expected_h: int) -> dict[str, Any]:
    """QA gates: duration, resolution, black frames/simple contrast via OpenCV/PIL."""
    import cv2
    from PIL import Image

    report: dict[str, Any] = {
        "video_path": str(path),
        "gates": {},
        "warnings": [],
        "passed": True,
    }
    probe = _ffprobe_metrics(path)
    report["ffprobe"] = probe

    # duration gate
    fmt = probe.get("format", {}) if isinstance(probe, dict) else {}
    try:
        actual_dur = float(fmt.get("duration", 0.0))
    except Exception:
        actual_dur = 0.0
    dur_tol = max(1.0, expected_duration * 0.05)
    dur_ok = abs(actual_dur - expected_duration) <= dur_tol if actual_dur > 0 else False
    report["gates"]["duration"] = {
        "expected_s": round(expected_duration, 3),
        "actual_s": round(actual_dur, 3),
        "tolerance_s": round(dur_tol, 3),
        "ok": bool(dur_ok),
    }
    if not dur_ok:
        report["warnings"].append("duration_mismatch")
        report["passed"] = False

    # resolution gate
    streams = probe.get("streams", []) if isinstance(probe, dict) else []
    vstreams = [s for s in streams if isinstance(s, dict) and s.get("codec_type") == "video"]
    w = int(vstreams[0].get("width", 0)) if vstreams else 0
    h = int(vstreams[0].get("height", 0)) if vstreams else 0
    res_ok = (w == expected_w and h == expected_h) if w and h else False
    report["gates"]["resolution"] = {"expected": [expected_w, expected_h], "actual": [w, h], "ok": bool(res_ok)}
    if not res_ok:
        report["warnings"].append("resolution_mismatch")
        report["passed"] = False

    # black frames / contrast via OpenCV sampling
    cap = cv2.VideoCapture(str(path))
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    black_frames = 0
    low_contrast_frames = 0
    sampled = 0
    sample_every = max(1, int(round(fps))) if fps > 0 else 30
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if idx % sample_every == 0:
            sampled += 1
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            mean = float(np.mean(gray))
            std = float(np.std(gray))
            if mean < 8.0 and std < 8.0:
                black_frames += 1
            if std < 10.0:
                low_contrast_frames += 1
        idx += 1
    cap.release()

    black_ratio = (black_frames / sampled) if sampled else 0.0
    low_contrast_ratio = (low_contrast_frames / sampled) if sampled else 0.0
    black_ok = black_ratio <= 0.2
    contrast_ok = low_contrast_ratio <= 0.5
    report["gates"]["black_frames"] = {
        "sampled": sampled,
        "black_frames": black_frames,
        "black_ratio": round(black_ratio, 4),
        "ok": bool(black_ok),
    }
    report["gates"]["contrast"] = {
        "sampled": sampled,
        "low_contrast_frames": low_contrast_frames,
        "low_contrast_ratio": round(low_contrast_ratio, 4),
        "ok": bool(contrast_ok),
    }
    if not black_ok:
        report["warnings"].append("too_many_black_frames")
        report["passed"] = False
    if not contrast_ok:
        report["warnings"].append("low_contrast_video")
        report["passed"] = False

    # simple PIL sanity check on first frame
    cap2 = cv2.VideoCapture(str(path))
    ok, frame = cap2.read()
    cap2.release()
    if ok:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb)
        report["gates"]["first_frame_decode"] = {"ok": True, "size": [img.size[0], img.size[1]]}
    else:
        report["gates"]["first_frame_decode"] = {"ok": False}
        report["warnings"].append("first_frame_decode_failed")
        report["passed"] = False

    report["frame_count_probe"] = frame_count
    report["fps_probe"] = fps
    return report


# -------------------------
# Main project render
# -------------------------

def render_project(
    project_path: str | Path,
    output_dir: str | Path,
    report_path: str | Path | None = None,
    *,
    output_basename: str | None = None,
) -> dict[str, Any]:
    project_path = Path(project_path).resolve()
    project_base = project_path.parent
    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if output_basename is None:
        # infer from report_path or default
        if report_path is not None:
            rp = Path(report_path)
            name = rp.stem
            if name.endswith("_report"):
                output_basename = name[:-7]
            else:
                output_basename = name
        else:
            output_basename = "factory_demo"
    output_basename = "".join(c for c in output_basename if c.isalnum() or c in ("-", "_")) or "factory_demo"
    report_path = Path(report_path).resolve() if report_path else (out_dir / f"{output_basename}_report.json")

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
    tts_api_key = os.environ.get("FISH_API_KEY")
    tts_voice_ref = os.environ.get("FISH_VOICE_REF", "536d3a5e000945adb7038665781a4aca")
    tts_model = os.environ.get("FISH_MODEL", "s2.1-pro-free")

    scenes = project.all_scenes()
    if not scenes:
        raise ValueError("Project contains no scenes")

    segment_paths: list[Path] = []
    scene_reports: list[dict[str, Any]] = []
    total_t0 = time.perf_counter()
    for i, scene in enumerate(scenes):
        scene._scene_index = i
        silent_seg = out_dir / f"_segment_{i:02d}_{scene.scene_id}_silent.mp4"
        seg_path = out_dir / f"_segment_{i:02d}_{scene.scene_id}.mp4"
        scene_report = render_scene_segment(scene, silent_seg, width, height, fps, crf, preset, pal)

        # audio
        audio_wav = out_dir / f"_segment_{i:02d}_{scene.scene_id}.wav"
        audio_report = _build_scene_audio(scene, project, project_base, audio_wav,
                                          tts_api_key=tts_api_key,
                                          tts_voice_ref=tts_voice_ref,
                                          tts_model=tts_model)
        _mux_audio(silent_seg, audio_wav, seg_path)
        scene_report["audio"] = audio_report
        scene_report["segment_path"] = str(seg_path)
        scene_report["segment_bytes"] = seg_path.stat().st_size if seg_path.exists() else 0
        scene_report["silent_segment_path"] = str(silent_seg)
        scene_reports.append(scene_report)
        segment_paths.append(seg_path)

    # subtitles
    srt_path = out_dir / f"{output_basename}.srt"
    srt_report = _write_srt(scenes, srt_path)

    final_path = out_dir / f"{output_basename}.mp4"
    concat_list_path = out_dir / f"_{output_basename}_concat_list.txt"
    _concat_with_transitions(segment_paths, scenes, final_path)
    total_elapsed = time.perf_counter() - total_t0

    probe = _ffprobe_metrics(final_path)
    total_duration = sum(float(s.duration_s) for s in scenes)
    total_frames = sum(int(r["frames"]) for r in scene_reports)

    qa_report = _qa_video(final_path, total_duration, width, height)

    report = {
        "project_path": str(project_path),
        "project_id": project.project_id,
        "title": project.title,
        "model_free": True,
        "output_video": str(final_path),
        "output_srt": str(srt_path),
        "output_report": str(report_path),
        "render_settings": {"width": width, "height": height, "fps": fps, "crf": crf, "preset": preset},
        "scene_count": len(scenes),
        "total_duration_s": round(total_duration, 3),
        "total_frames": total_frames,
        "total_render_seconds": round(total_elapsed, 3),
        "overall_fps_throughput": round(total_frames / total_elapsed, 3) if total_elapsed > 0 else None,
        "scene_reports": scene_reports,
        "srt": srt_report,
        "ffprobe": probe,
        "qa": qa_report,
        "artifacts": {
            "segments": [str(p) for p in segment_paths],
            "silent_segments": [str(out_dir / f"_segment_{i:02d}_{s.scene_id}_silent.mp4") for i, s in enumerate(scenes)],
            "audio_wavs": [str(out_dir / f"_segment_{i:02d}_{s.scene_id}.wav") for i, s in enumerate(scenes)],
            "concat_list": str(concat_list_path),
            "srt": str(srt_path),
        },
    }

    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render a documentary_factory project to MP4 + SRT + QA report.")
    parser.add_argument("--project", required=True, help="Path to project JSON")
    parser.add_argument("--output-dir", required=True, help="Output directory")
    parser.add_argument("--report", default=None, help="Optional report JSON path")
    args = parser.parse_args(argv)

    report = render_project(args.project, args.output_dir, args.report)
    print(json.dumps({
        "project_id": report["project_id"],
        "output_video": report["output_video"],
        "output_srt": report.get("output_srt"),
        "output_report": report["output_report"],
        "scene_count": report["scene_count"],
        "total_duration_s": report["total_duration_s"],
        "total_render_seconds": report["total_render_seconds"],
        "qa_passed": report.get("qa", {}).get("passed"),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
