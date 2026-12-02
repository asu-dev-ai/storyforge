"""Part 3 end-to-end demo: jobs + semantic render + SFX/subtitles/QA.

Produces:
- documentary_factory/examples/output/part3_demo.mp4
- documentary_factory/examples/output/part3_demo.srt
- documentary_factory/examples/output/part3_demo_report.json (includes QA gates)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from documentary_factory.jobs.queue import JobQueue
from documentary_factory.integration.render_project import render_project


def build_demo_project() -> dict:
    return {
        "project_id": "part3_demo_001",
        "title": "Part 3 Factory Demo",
        "description": "Model-free end-to-end demo with transitions, SFX, subtitles, and QA.",
        "visual_style": {"palette": "documentary", "width": 1280, "height": 720, "fps": 30},
        "render_settings": {"width": 1280, "height": 720, "fps": 30, "crf": 18, "preset": "veryfast"},
        "metadata": {"model_free": True, "demo": "part3"},
        "scenes": [
            {
                "scene_id": "scene_01_intro",
                "duration_s": 4.0,
                "narration": "Welcome to the documentary factory. This demo renders scenes with deterministic visuals.",
                "environment": "office",
                "background": "office",
                "characters": [
                    {"id": "host", "role": "presenter", "pose": "presenting", "expression": "happy", "x": 420, "y": 430, "facing": 1},
                    {"id": "guest", "role": "listener", "pose": "standing", "expression": "neutral", "x": 760, "y": 435, "facing": -1},
                ],
                "camera": {"start": {"x": 0, "y": 0, "zoom": 1.0}, "end": {"x": 40, "y": -10, "zoom": 1.03}},
                "objects": [{"type": "label", "text": "Part 3: Integration + QA", "x": 70, "y": 320}],
                "sfx_cues": [{"t": 0.2, "type": "whoosh", "duration_s": 0.4, "volume": 0.16}],
                "transitions": {"to_next": "fade", "duration_s": 0.5},
                "asset_refs": {"icons": ["assets/icons/camera.png"], "markers": ["assets/markers/map_pin_red.png"]},
            },
            {
                "scene_id": "scene_02_metrics",
                "duration_s": 4.0,
                "narration": "Charts, captions, and audio cues are composed into a final video with quality checks.",
                "environment": "infographic",
                "background": "infographic",
                "characters": [],
                "camera": {"start": {"x": 0, "y": 0, "zoom": 1.0}, "end": {"x": 0, "y": 0, "zoom": 1.02}},
                "objects": [
                    {"type": "bar_chart", "title": "Pipeline Stages", "labels": ["Script", "Visuals", "Audio", "QA"], "values": [100, 90, 85, 95], "x": 90, "y": 110, "w": 520, "h": 320},
                    {"type": "label", "text": "Deterministic, model-free output", "x": 90, "y": 470},
                ],
                "sfx_cues": [{"t": 0.4, "type": "pop", "duration_s": 0.2, "volume": 0.14}, {"t": 1.2, "type": "beep", "freq": 880, "duration_s": 0.12, "volume": 0.1}],
                "transitions": {"to_next": "cut", "duration_s": 0.0},
            },
        ],
    }


def main() -> int:
    base = Path(__file__).resolve().parents[1]
    out_dir = base / "examples" / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    project_path = out_dir / "part3_demo_project.json"
    report_path = out_dir / "part3_demo_report.json"

    project = build_demo_project()
    project_path.write_text(json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Job system demo
    jobs_root = base / ".factory" / "jobs"
    q = JobQueue(jobs_root)
    scene_ids = [s["scene_id"] for s in project["scenes"]]
    job = q.create_job(job_type="documentary", payload={"project_path": str(project_path), "project_id": project["project_id"]}, scenes=scene_ids)
    for sid in scene_ids:
        q.mark_scene_running(job["job_id"], sid)
        q.mark_scene_completed(job["job_id"], sid, metadata={"demo": True})
    job = q.set_job_status(job["job_id"], "completed")

    report = render_project(project_path, out_dir, report_path, output_basename="part3_demo")
    report["job_demo"] = {
        "jobs_root": str(jobs_root),
        "job_id": job["job_id"],
        "job_status": q.get_job(job["job_id"])["status"],
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    summary = {
        "output_video": report["output_video"],
        "output_srt": report["output_srt"],
        "output_report": report["output_report"],
        "qa_passed": report.get("qa", {}).get("passed"),
        "scene_count": report.get("scene_count"),
        "total_duration_s": report.get("total_duration_s"),
        "job_status": report["job_demo"]["job_status"],
    }
    print(json.dumps(summary, indent=2))
    return 0 if report.get("qa", {}).get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
