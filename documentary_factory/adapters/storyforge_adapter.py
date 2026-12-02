from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..core.project import Project
from ..core.scene_spec import SceneSpec, ValidationError
from ..core.validate import validate_project, validate_scene

ALLOWED_SCENES = {
    "office_wide",
    "hotel_suite_interior",
    "hotel_suite_closeup",
    "top_down_table",
    "street_night",
    "map_dotted_route",
    "black_chapter_card",
    "polaroid_ending",
    "lower_third",
}

ALLOWED_CAMERA_MOVES = {
    "push_in",
    "pull_back",
    "pan_right",
    "pan_left",
    "rotate_cw",
    "rotate_ccw",
    "orbit",
    "zoom_punch",
}

SCENE_HINTS = {
    "office": "office_wide",
    "hotel": "hotel_suite_interior",
    "suite": "hotel_suite_interior",
    "close": "hotel_suite_closeup",
    "table": "top_down_table",
    "street": "street_night",
    "night": "street_night",
    "map": "map_dotted_route",
    "route": "map_dotted_route",
    "card": "black_chapter_card",
    "chapter": "black_chapter_card",
    "polaroid": "polaroid_ending",
    "ending": "polaroid_ending",
    "lower": "lower_third",
}

CAMERA_HINTS = {
    "push": "push_in",
    "pull": "pull_back",
    "pan_right": "pan_right",
    "pan-left": "pan_left",
    "pan_left": "pan_left",
    "left": "pan_left",
    "right": "pan_right",
    "rotate_cw": "rotate_cw",
    "rotate_ccw": "rotate_ccw",
    "orbit": "orbit",
    "zoom": "zoom_punch",
    "punch": "zoom_punch",
    "static": "push_in",
}


def load_scene_or_project(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValidationError("Input JSON must be an object")
    return data


def _as_scenes(data: dict[str, Any]) -> list[dict[str, Any]]:
    if "project_id" in data or "chapters" in data or ("scenes" in data and isinstance(data.get("scenes"), list) and data.get("scenes") and isinstance(data["scenes"][0], dict) and "scene_id" in data["scenes"][0] and ("chapters" in data or "project_id" in data)):
        errors = validate_project(data)
        if errors:
            raise ValidationError("; ".join(errors))
        project = Project.from_dict(data)
        scenes = [s.to_dict() for s in project.all_scenes()]
        return scenes

    # Allow project-like payload with only scenes + optional metadata.
    if "scenes" in data and isinstance(data.get("scenes"), list) and "scene_id" not in data:
        # Validate as project-ish by giving a synthetic project_id if missing.
        project_data = dict(data)
        project_data.setdefault("project_id", project_data.get("id", "project"))
        errors = validate_project(project_data)
        if errors:
            raise ValidationError("; ".join(errors))
        project = Project.from_dict(project_data)
        return [s.to_dict() for s in project.all_scenes()]

    errors = validate_scene(data)
    if errors:
        raise ValidationError("; ".join(errors))
    return [SceneSpec.from_dict(data).to_dict()]


def _pick_scene_name(scene: dict[str, Any], index: int, total: int) -> str:
    for key in ["storyforge_scene", "scene"]:
        val = scene.get(key)
        if isinstance(val, str) and val in ALLOWED_SCENES:
            return val
    camera = scene.get("camera")
    if isinstance(camera, dict):
        for key in ["scene", "storyforge_scene"]:
            val = camera.get(key)
            if isinstance(val, str) and val in ALLOWED_SCENES:
                return val
    text = " ".join(
        str(scene.get(k, "") or "") for k in ["environment", "background", "scene_id", "narration"]
    ).lower()
    for hint, mapped in SCENE_HINTS.items():
        if hint in text:
            return mapped
    if index == total - 1 and total > 1:
        return "polaroid_ending"
    return "office_wide"


def _pick_camera(scene: dict[str, Any], scene_name: str) -> str:
    camera = scene.get("camera")
    if isinstance(camera, str):
        raw = camera.strip().lower().replace(" ", "_").replace("-", "_")
        if raw in ALLOWED_CAMERA_MOVES:
            return raw
        for hint, mapped in CAMERA_HINTS.items():
            if hint in raw:
                return mapped
    if isinstance(camera, dict):
        for key in ["move", "type", "name", "preset"]:
            val = camera.get(key)
            if isinstance(val, str):
                raw = val.strip().lower().replace(" ", "_").replace("-", "_")
                if raw in ALLOWED_CAMERA_MOVES:
                    return raw
                for hint, mapped in CAMERA_HINTS.items():
                    if hint in raw:
                        return mapped
    if scene_name in ("black_chapter_card", "polaroid_ending"):
        return "pull_back"
    return "push_in"


def _speaker_for_scene(scene: dict[str, Any], scene_name: str) -> str:
    if scene_name == "black_chapter_card":
        return "CARD"
    for key in ["speaker", "voice", "narrator"]:
        val = scene.get(key)
        if isinstance(val, str) and val.strip():
            speaker = val.strip().upper()
            if speaker == "__CARD__":
                return "CARD"
            return speaker
    return "NARRATOR"


def _line_id(scene: dict[str, Any], index: int, speaker: str) -> str:
    raw = scene.get("scene_id")
    if isinstance(raw, str) and raw.strip():
        base = "".join(ch if ch.isalnum() or ch in "_-" else "_" for ch in raw.strip())
        base = base.strip("_") or f"scene_{index + 1}"
    else:
        base = f"scene_{index + 1}"
    if speaker == "CARD":
        return f"c{index + 1}_{base}" if not base.lower().startswith("c") else base
    return base


def _captions(scene: dict[str, Any], t0: float, scene_name: str) -> list[dict[str, Any]]:
    captions = []
    raw_caps = scene.get("captions")
    if isinstance(raw_caps, list):
        for cap in raw_caps:
            if isinstance(cap, dict) and "text" in cap:
                t = cap.get("t", t0 + 0.2)
                try:
                    t = float(t)
                except Exception:
                    t = t0 + 0.2
                captions.append({"t": round(t, 3), "text": str(cap["text"])})
    if captions:
        return captions
    if scene_name == "black_chapter_card":
        text = str(scene.get("narration") or scene.get("title") or scene.get("scene_id") or "CHAPTER").strip()
        if text:
            captions.append({"t": round(t0 + 0.2, 3), "text": text.upper()})
    return captions


def _normalize_sfx_cues(scene: dict[str, Any], t0: float, duration: float) -> list[float]:
    out: list[float] = []
    for cue in scene.get("sfx_cues", []) or []:
        t = None
        if isinstance(cue, dict):
            for k in ["t", "time", "at", "offset_s", "start_s"]:
                if k in cue:
                    try:
                        t = float(cue[k])
                        if k == "offset_s":
                            t = t0 + t
                        break
                    except Exception:
                        pass
        elif isinstance(cue, (int, float)) and not isinstance(cue, bool):
            t = float(cue)
            if 0 <= t <= duration:
                t = t0 + t
        if t is None:
            continue
        if t < t0:
            t = t0 + t
        t = max(t0, min(t0 + duration, t))
        out.append(round(t, 3))
    return out


def adapt_to_storyforge(data: dict[str, Any], out_dir: str | Path) -> dict[str, Any]:
    scenes = _as_scenes(data)
    if not scenes:
        raise ValidationError("No scenes found to adapt")

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    script_lines: list[dict[str, Any]] = []
    shots: list[dict[str, Any]] = []
    cues = {
        "duration_s": 0.0,
        "bpm": 108,
        "key": "Dm",
        "cuts_to_silence": [],
        "stings": [],
        "whips": [],
        "pops": [],
        "thuds": [],
        "shots": [],
        "ticks": [],
        "paper": [],
        "steps": [],
        "dings": [],
        "scribbles": [],
        "shutters": [],
        "engines": [],
    }

    cursor = 0.0
    total = len(scenes)
    for i, scene in enumerate(scenes):
        duration = float(scene.get("duration_s", 0.0) or 0.0)
        if duration <= 0:
            raise ValidationError(f"scene {scene.get('scene_id', i)} has invalid duration_s")
        t0 = round(cursor, 3)
        t1 = round(cursor + duration, 3)
        scene_name = _pick_scene_name(scene, i, total)
        speaker = _speaker_for_scene(scene, scene_name)
        line_id = _line_id(scene, i, speaker)
        narration = str(scene.get("narration") or "").strip()
        if not narration:
            narration = str(scene.get("description") or scene.get("scene_id") or f"Scene {i + 1}").strip()

        script_speaker = "__CARD__" if speaker == "CARD" else speaker
        script_lines.append({"id": line_id, "speaker": script_speaker, "text": narration})

        shot = {
            "id": i + 1,
            "line_id": line_id,
            "t0": t0,
            "t1": t1,
            "scene": scene_name,
            "speaker": "CARD" if speaker == "CARD" else speaker,
            "character": scene.get("characters", [None])[0] if isinstance(scene.get("characters"), list) and scene.get("characters") else None,
            "camera": _pick_camera(scene, scene_name),
            "focus": [960, 540],
        }
        captions = _captions(scene, t0, scene_name)
        if captions:
            shot["captions"] = captions
        shots.append(shot)

        for t in _normalize_sfx_cues(scene, t0, duration):
            cues["shots"].append(t)

        cursor += duration

    cues["duration_s"] = round(cursor, 3)
    cues["shots"] = sorted(set(cues["shots"]))

    script_obj = {"lines": script_lines}
    shots_obj = {"duration_s": round(cursor, 3), "shots": shots}

    (out_path / "script.json").write_text(json.dumps(script_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_path / "shots.json").write_text(json.dumps(shots_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_path / "cues.json").write_text(json.dumps(cues, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return {
        "out_dir": str(out_path),
        "script": str(out_path / "script.json"),
        "shots": str(out_path / "shots.json"),
        "cues": str(out_path / "cues.json"),
        "scene_count": len(scenes),
        "duration_s": round(cursor, 3),
    }
