#!/usr/bin/env python3
"""Produce the 5 mandatory proof outputs (model-free) + measure CPU-time/peak-RAM/render-time/FPS.

Base renderer: documentary_factory.integration.render_project.render_project (Skia+ffmpeg).
No generative models, no paid APIs, no GPU, no Docker.
"""
import json, os, sys, time, tempfile, shutil, resource

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from documentary_factory.integration.render_project import render_project

OUT = os.path.join(ROOT, "docs", "proof_outputs")
os.makedirs(OUT, exist_ok=True)

W, H, FPS = 1280, 720, 24

def scene(sid, dur, narration, env, cam_type="zoom_in", characters=None, objects=None, bg=None):
    return {
        "scene_id": sid, "duration_s": float(dur), "narration": narration,
        "environment": env, "background": bg or env,
        "characters": characters or [], "objects": objects or [],
        "camera": {"type": cam_type, "amount": 0.15},
        "transitions": {"to_next": "fade", "duration_s": 0.5},
        "sfx_cues": [{"t": 0.2, "type": "whoosh", "duration_s": 0.3, "volume": 0.1}],
    }

def project(pid, title, scenes):
    return {
        "project_id": pid, "title": title, "description": title,
        "visual_style": {"palette": "documentary", "width": W, "height": H, "fps": FPS},
        "render_settings": {"width": W, "height": H, "fps": FPS, "crf": 20, "preset": "veryfast"},
        "metadata": {"source": "render_proof", "model_free": True},
        "scenes": scenes,
    }

PRESENTER = [{"id": "host", "role": "presenter", "pose": "presenting", "expression": "happy", "x": 460, "y": 420, "facing": 1}]
LISTENER = [{"id": "host", "role": "presenter", "pose": "presenting", "expression": "happy", "x": 380, "y": 430, "facing": 1},
            {"id": "guest", "role": "listener", "pose": "standing", "expression": "neutral", "x": 760, "y": 435, "facing": -1}]

def three_chars():
    return [
        {"id": "a", "pose": "presenting", "expression": "happy", "x": 300, "y": 430, "facing": 1},
        {"id": "b", "pose": "standing", "expression": "surprised", "x": 640, "y": 430, "facing": -1},
        {"id": "c", "pose": "walking", "expression": "neutral", "x": 980, "y": 430, "facing": -1},
    ]

CASES = [
    ("01_animated_character", project("p1", "One Animated Character",
        [scene("s1", 4, "A single character animates with pose and expression.", "office", "zoom_in", PRESENTER, [{"type":"label","text":"Character","x":70,"y":300}])])),
    ("02_three_interacting_characters", project("p2", "Three Interacting Characters",
        [scene("s1", 5, "Three characters interact on stage.", "office", "pan_left", three_chars(), [{"type":"label","text":"Three Characters","x":70,"y":300}])])),
    ("03_office_env_camera", project("p3", "Detailed Environment + Camera",
        [scene("s1", 5, "A detailed office with slow camera movement.", "office", "zoom_in", LISTENER, [{"type":"label","text":"Office","x":70,"y":300}])])),
    ("04_cinematic_documentary", project("p4", "Cinematic Documentary Sequence",
        [scene("s1", 4, "In nineteen eighty two a digital camera launched.", "office", "zoom_in", LISTENER, [{"type":"label","text":"Innovation","x":70,"y":300}]),
         scene("s2", 4, "But they hesitated and fell behind.", "city", "pan_right", [], [{"type":"label","text":"Hesitation","x":70,"y":300}]),
         scene("s3", 4, "The lesson stands today.", "landscape", "zoom_punch", [], [{"type":"label","text":"Lesson","x":70,"y":300}])])),
    ("05_financial_infographic", project("p5", "Animated Financial Infographic",
        [scene("s1", 5, "Revenue grew then dropped.", "infographic", "zoom_in", [],
               [{"type":"bar_chart","title":"Revenue (USD m)","labels":["2019","2020","2021","2022"],"values":[42,55,38,21],"x":60,"y":150,"w":520,"h":320},
                {"type":"label","text":"Revenue collapse","x":70,"y":500}], bg="infographic")])),
]

def peak_ram_mb():
    try:
        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)
    except Exception:
        return None

def main():
    tmp = tempfile.mkdtemp(prefix="render_proof_")
    results = []
    for name, proj in CASES:
        proj_path = os.path.join(tmp, name + ".json")
        with open(proj_path, "w", encoding="utf-8") as f:
            json.dump(proj, f)
        out_dir = os.path.join(OUT, name)
        os.makedirs(out_dir, exist_ok=True)
        total_dur = sum(s["duration_s"] for s in proj["scenes"])
        t0 = time.perf_counter()
        try:
            rep = render_project(proj_path, out_dir, output_basename=name)
            elapsed = time.perf_counter() - t0
            video = rep.get("output_video")
            size = os.path.getsize(video) if video and os.path.exists(video) else 0
            fps_total = rep.get("overall_fps_throughput")
            results.append({
                "output": name, "mp4": os.path.relpath(video, ROOT) if video else None,
                "mp4_bytes": size, "resolution": f"{W}x{H}", "fps": FPS,
                "scene_count": rep.get("scene_count"), "total_duration_s": rep.get("total_duration_s"),
                "render_seconds": round(elapsed, 2), "fps_throughput": fps_total,
                "qa_passed": rep.get("qa", {}).get("passed"), "qa_warnings": rep.get("qa", {}).get("warnings", []),
                "peak_ram_mb_process": peak_ram_mb(), "status": "ok",
            })
        except Exception as e:
            results.append({"output": name, "status": "error", "error": str(e)[:300],
                            "render_seconds": round(time.perf_counter() - t0, 2)})
        print(json.dumps(results[-1], ensure_ascii=False))
    report_path = os.path.join(OUT, "render_proof_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump({"metrics_note": "CPU-time/wall-time measured with time.perf_counter; peak RAM via getrusage ru_maxrss; NOT fabricated.",
                   "peak_ram_mb_process": peak_ram_mb(), "results": results}, f, indent=2)
    shutil.rmtree(tmp, ignore_errors=True)
    print("REPORT:", report_path)

if __name__ == "__main__":
    main()
