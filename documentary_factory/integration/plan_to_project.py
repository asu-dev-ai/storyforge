"""Convert a Storyforge ContentPlan JSON into a documentary_factory project JSON.

Accepts the plan shape produced by ``cf-worker/src/prompt-engine.ts`` and stored by
``/api/generate/plan`` (and committed verbatim by ``/api/github/commit-plan``):

- envelope form: ``{"id": ..., "input": {...}, "plan": {"scenes": [...], "seo": {...}, ...}}``
- bare plan form: ``{"scenes": [...], "seo": {...}, ...}`` (the raw model output)

Every missing/odd field is handled defensively (defaults + notes), and the emitted
project is validated with ``documentary_factory.core.validate.validate_project`` before
it is written, so downstream ``render_project`` will not receive an invalid payload.

Usage:
    python -m documentary_factory.integration.plan_to_project \
        --plan content/plans/sample-plan.json \
        --out build/content_plan_project.json
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from documentary_factory.core.validate import validate_project

DEFAULT_DURATION_S = 8.0
MIN_DURATION_S = 0.5
MAX_DURATION_S = 120.0
DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
DEFAULT_FPS = 30


# ---------------------------------------------------------------------------
# small coercion helpers (never raise on bad model output)
# ---------------------------------------------------------------------------

def _text(value: Any, default: str = "") -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return default


def _number(value: Any, default: float) -> float:
    if isinstance(value, bool) or value is None:
        return default
    if isinstance(value, (int, float)):
        n = float(value)
    elif isinstance(value, str):
        try:
            n = float(value.strip())
        except (ValueError, AttributeError):
            return default
    else:
        return default
    if not math.isfinite(n):
        return default
    return n


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [_text(v) for v in value if _text(v)]


def _slug(value: str, fallback: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_-]+", "_", value or "").strip("_")
    s = re.sub(r"_{2,}", "_", s)
    return s[:64] or fallback


def _environment_from(*parts: str) -> str:
    """Map free-form plan text to one of the renderer's backgrounds."""
    blob = " ".join(p for p in parts if p).lower()
    if any(k in blob for k in ("chart", "graph", "metric", "data", "statistic", "infographic", "dashboard", "number")):
        return "infographic"
    if any(k in blob for k in ("city", "street", "urban", "skyline", "night")):
        return "city"
    if any(k in blob for k in ("nature", "landscape", "outdoor", "mountain", "forest", "ocean", "sea", "river", "field", "sky")):
        return "landscape"
    if any(k in blob for k in ("office", "desk", "meeting", "team", "workspace", "studio", "workshop")):
        return "office"
    return "office"


# ---------------------------------------------------------------------------
# plan -> project
# ---------------------------------------------------------------------------

def extract_plan(data: Any) -> tuple[dict[str, Any], str, dict[str, Any], list[str]]:
    """Return (plan_body, plan_id, plan_input, notes) from either accepted shape."""
    notes: list[str] = []
    if not isinstance(data, dict):
        raise ValueError("plan JSON must be an object")

    plan_id = _text(data.get("id"))
    plan_input = data.get("input") if isinstance(data.get("input"), dict) else {}
    inner = data.get("plan")
    if isinstance(inner, dict):
        if not plan_id:
            plan_id = _text(inner.get("id"))
        return inner, plan_id, plan_input, notes
    if "scenes" in data or "seo" in data:
        return data, plan_id, plan_input, notes
    raise ValueError("plan JSON has neither a 'plan' object nor 'scenes'/'seo' keys")


def _scene_spec(raw: Any, idx: int, caption: str, notes: list[str]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        notes.append(f"scenes[{idx}] was not an object; replaced with defaults")
        raw = {}

    scene_id = _slug(_text(raw.get("id")), f"scene_{idx:02d}")

    raw_duration = raw.get("duration_seconds", raw.get("duration", raw.get("duration_s")))
    duration = _number(raw_duration, DEFAULT_DURATION_S)
    if raw_duration is None:
        notes.append(f"{scene_id}: duration_seconds missing; defaulted to {DEFAULT_DURATION_S}s")
    duration = min(max(duration, MIN_DURATION_S), MAX_DURATION_S)

    narration = _text(raw.get("narration"))
    on_screen_text = _text(raw.get("on_screen_text"))
    title = _text(raw.get("title"))
    if not narration:
        narration = on_screen_text or title
        if narration:
            notes.append(f"{scene_id}: narration missing; fell back to on-screen text/title")
        else:
            notes.append(f"{scene_id}: narration missing; subtitle placeholder will be used")

    visual_prompt = _text(raw.get("visual_prompt")) or _text(raw.get("image_prompt"))
    environment = _environment_from(visual_prompt, title, on_screen_text)

    # On-screen labels: scene title text first, plan caption second (index-aligned).
    objects: list[dict[str, Any]] = []
    label_text = on_screen_text or title
    if label_text:
        objects.append({"type": "label", "text": label_text[:90], "x": 70, "y": 300})
    caption_clean = _text(caption)
    if caption_clean and caption_clean != label_text:
        objects.append({"type": "label", "text": caption_clean[:90], "x": 70, "y": 545})

    # Deterministic characters: figures only where a figure reads naturally.
    characters: list[dict[str, Any]] = []
    if environment in ("office", "city"):
        characters = [
            {"id": "host", "role": "presenter", "pose": "presenting", "expression": "happy", "x": 430, "y": 430, "facing": 1},
            {"id": "guest", "role": "listener", "pose": "standing", "expression": "neutral", "x": 760, "y": 435, "facing": -1},
        ]

    if environment == "infographic":
        camera = {"start": {"x": 0, "y": 0, "zoom": 1.0}, "end": {"x": 0, "y": 0, "zoom": 1.02}}
    else:
        camera = {"start": {"x": 0, "y": 0, "zoom": 1.0}, "end": {"x": 30, "y": -6, "zoom": 1.03}}

    sfx_cues: list[dict[str, Any]] = []
    if _text(raw.get("sfx_music_cue")):
        sfx_cues.append({"t": 0.2, "type": "whoosh", "duration_s": 0.4, "volume": 0.12})

    return {
        "scene_id": scene_id,
        "duration_s": round(duration, 3),
        "narration": narration,
        "environment": environment,
        "background": environment,
        "characters": characters,
        "objects": objects,
        "camera": camera,
        "lighting": "clean",
        "motion_effects": ["subtle_camera_move"],
        "sfx_cues": sfx_cues,
        "asset_refs": {},
    }


def plan_to_project(
    data: Any,
    *,
    project_id: str | None = None,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    fps: int = DEFAULT_FPS,
) -> dict[str, Any]:
    plan, plan_id, plan_input, notes = extract_plan(data)

    raw_scenes = plan.get("scenes")
    if not isinstance(raw_scenes, list) or not raw_scenes:
        raise ValueError("plan.scenes must be a non-empty array")

    captions = _string_list(plan.get("captions"))
    scenes: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for i, raw in enumerate(raw_scenes, start=1):
        spec = _scene_spec(raw, i, captions[i - 1] if i - 1 < len(captions) else "", notes)
        base = spec["scene_id"]
        n = 2
        while spec["scene_id"] in seen_ids:
            spec["scene_id"] = f"{base}_{n}"
            n += 1
        seen_ids.add(spec["scene_id"])
        scenes.append(spec)

    seo = plan.get("seo") if isinstance(plan.get("seo"), dict) else {}
    title_options = _string_list(plan.get("title_options"))
    title = (
        _text(seo.get("title"))
        or (title_options[0] if title_options else "")
        or _text(plan.get("idea_summary"))
        or _text(plan_input.get("idea"))
        or plan_id
        or "content_plan"
    )
    description = (
        _text(plan.get("idea_summary"))
        or _text(plan.get("hook"))
        or _text(plan.get("script"))[:200]
        or (f"Rendered from content plan {plan_id}" if plan_id else "Rendered from content plan")
    )

    resolved_project_id = _slug(_text(project_id), "") or _slug(plan_id, "") or _slug(title, "content_plan")

    total_duration = round(sum(float(s["duration_s"]) for s in scenes), 3)
    declared_total = plan.get("total_duration_seconds", plan.get("total_duration"))
    if declared_total is not None:
        declared = _number(declared_total, 0.0)
        if declared > 0 and abs(declared - total_duration) > 1.0:
            notes.append(
                f"declared total duration {declared}s differs from summed scene durations {total_duration}s; using summed value"
            )

    # Keep a trace of the original prompts for auditability (no invented content).
    scene_sources = []
    for raw, spec in zip(raw_scenes, scenes):
        raw = raw if isinstance(raw, dict) else {}
        scene_sources.append(
            {
                "scene_id": spec["scene_id"],
                "plan_scene_id": _text(raw.get("id")),
                "title": _text(raw.get("title")),
                "visual_prompt": _text(raw.get("visual_prompt")) or _text(raw.get("image_prompt")),
                "image_prompt": _text(raw.get("image_prompt")),
                "motion_camera": _text(raw.get("motion_camera")),
                "sfx_music_cue": _text(raw.get("sfx_music_cue")),
                "on_screen_text": _text(raw.get("on_screen_text")),
            }
        )

    return {
        "project_id": resolved_project_id,
        "title": title[:120],
        "description": description[:400],
        "visual_style": {"palette": "documentary", "width": width, "height": height, "fps": fps},
        "render_settings": {"width": width, "height": height, "fps": fps, "crf": 18, "preset": "veryfast"},
        "metadata": {
            "source": "content_plan",
            "converted_by": "documentary_factory.integration.plan_to_project",
            "plan_id": plan_id or None,
            "plan_input": plan_input,
            "seo": {
                "title": _text(seo.get("title")),
                "description": _text(seo.get("description")),
                "tags": _string_list(seo.get("tags")),
                "hashtags": _string_list(seo.get("hashtags")),
                "chapters": seo.get("chapters") if isinstance(seo.get("chapters"), list) else [],
            },
            "captions": captions,
            "total_duration_s": total_duration,
            "scene_count": len(scenes),
            "model_free": True,
            "conversion_notes": notes,
            "scene_sources": scene_sources,
        },
        "scenes": scenes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert a ContentPlan JSON into a documentary_factory project JSON.")
    parser.add_argument("--plan", required=True, help="Path to the content plan JSON")
    parser.add_argument("--out", required=True, help="Path to write the project JSON")
    parser.add_argument("--project-id", default=None, help="Override the generated project_id")
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS)
    args = parser.parse_args(argv)

    plan_path = Path(args.plan)
    if not plan_path.is_file():
        print(f"ERROR: plan file not found: {plan_path}", file=sys.stderr)
        return 2

    try:
        data = json.loads(plan_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR: plan file is not valid JSON: {exc}", file=sys.stderr)
        return 2

    try:
        project = plan_to_project(
            data,
            project_id=args.project_id,
            width=args.width,
            height=args.height,
            fps=args.fps,
        )
    except ValueError as exc:
        print(f"ERROR: cannot convert plan: {exc}", file=sys.stderr)
        return 2

    errors = validate_project(project)
    if errors:
        print("ERROR: generated project failed validation:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    meta = project["metadata"]
    print(
        json.dumps(
            {
                "ok": True,
                "plan": str(plan_path),
                "out": str(out_path),
                "project_id": project["project_id"],
                "title": project["title"],
                "scene_count": meta["scene_count"],
                "total_duration_s": meta["total_duration_s"],
                "validation_errors": [],
                "conversion_notes": meta["conversion_notes"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
