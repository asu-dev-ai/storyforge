from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from .adapters.storyforge_adapter import adapt_to_storyforge, load_scene_or_project
    from .core.validate import validate_project, validate_scene
    from .jobs.queue import JobQueue, JobQueueError
except ImportError:  # Allows `python documentary_factory/cli.py ...`
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from documentary_factory.adapters.storyforge_adapter import adapt_to_storyforge, load_scene_or_project
    from documentary_factory.core.validate import validate_project, validate_scene
    from documentary_factory.jobs.queue import JobQueue, JobQueueError


DEFAULT_JOBS_ROOT = ".factory/jobs"


def _load_json(path: str) -> dict:
    with Path(path).open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("Input JSON must be an object")
    return data


def cmd_dashboard(args: argparse.Namespace) -> int:
    try:
        from .dashboard.__main__ import main as dashboard_main
    except ImportError:
        from documentary_factory.dashboard.__main__ import main as dashboard_main

    argv: list[str] = ["--host", args.host, "--port", str(args.port)]
    if args.jobs_dir:
        argv.extend(["--jobs-dir", args.jobs_dir])
    if args.output_dir:
        argv.extend(["--output-dir", args.output_dir])
    if args.reload:
        argv.append("--reload")
    return dashboard_main(argv)


def _queue(args: argparse.Namespace) -> JobQueue:
    root = getattr(args, "jobs_root", None) or DEFAULT_JOBS_ROOT
    return JobQueue(root)


def cmd_validate_scene(args: argparse.Namespace) -> int:
    data = _load_json(args.json)
    errors = validate_scene(data)
    if errors:
        print("INVALID")
        for err in errors:
            print(f"- {err}")
        return 1
    print("VALID")
    return 0


def cmd_to_storyforge(args: argparse.Namespace) -> int:
    data = load_scene_or_project(args.project_json)
    # Best-effort: accept scene or project payload.
    if "scene_id" in data and "project_id" not in data and "chapters" not in data and "scenes" not in data:
        errors = validate_scene(data)
    else:
        # allow project-like scene lists without project_id by synthesizing.
        if "project_id" not in data and "scenes" in data and isinstance(data.get("scenes"), list):
            data = dict(data)
            data.setdefault("project_id", data.get("id", "project"))
        errors = validate_project(data) if ("project_id" in data or "chapters" in data or "scenes" in data) else validate_scene(data)
    if errors:
        print("INVALID INPUT")
        for err in errors:
            print(f"- {err}")
        return 1

    result = adapt_to_storyforge(data, args.out)
    print(f"Wrote Storyforge files to {result['out_dir']}")
    print(f"- script.json: {result['script']}")
    print(f"- shots.json:  {result['shots']}")
    print(f"- cues.json:   {result['cues']}")
    print(f"Scenes: {result['scene_count']}  Duration: {result['duration_s']}s")
    return 0


def _extract_scene_ids(project_data: dict) -> list[str]:
    # Accept scene, project with scenes, or project with chapters/beats/scenes
    if "scene_id" in project_data and "scenes" not in project_data and "chapters" not in project_data:
        return [str(project_data["scene_id"])]
    if isinstance(project_data.get("scenes"), list):
        out = []
        for i, s in enumerate(project_data["scenes"]):
            if isinstance(s, dict):
                out.append(str(s.get("scene_id") or f"scene_{i+1:03d}"))
            elif isinstance(s, str):
                out.append(s)
        if out:
            return out
    out = []
    for ch in project_data.get("chapters", []) or []:
        if not isinstance(ch, dict):
            continue
        for beat in ch.get("beats", []) or []:
            if not isinstance(beat, dict):
                continue
            for i, s in enumerate(beat.get("scenes", []) or []):
                if isinstance(s, dict):
                    out.append(str(s.get("scene_id") or f"scene_{i+1:03d}"))
    return out


def cmd_job_submit(args: argparse.Namespace) -> int:
    project = _load_json(args.project_json)
    scene_ids = _extract_scene_ids(project)
    if not scene_ids:
        raise JobQueueError("No scenes found in project JSON")
    q = _queue(args)
    payload = {
        "project_path": str(Path(args.project_json).resolve()),
        "project_id": project.get("project_id") or project.get("id"),
        "title": project.get("title"),
    }
    job = q.create_job(job_type="documentary", payload=payload, scenes=scene_ids)
    print(json.dumps({"job_id": job["job_id"], "status": job["status"], "scene_count": len(scene_ids), "root": str(q.root)}, indent=2))
    return 0


def cmd_job_status(args: argparse.Namespace) -> int:
    q = _queue(args)
    if args.recover_stale:
        q.recover_stale_jobs(stale_after_seconds=args.stale_seconds)
    job = q.get_job(args.job_id)
    print(json.dumps(job, indent=2, ensure_ascii=False))
    return 0


def cmd_job_list(args: argparse.Namespace) -> int:
    q = _queue(args)
    if args.recover_stale:
        q.recover_stale_jobs(stale_after_seconds=args.stale_seconds)
    jobs = q.list_jobs(status=args.status)
    summary = [
        {
            "job_id": j["job_id"],
            "status": j["status"],
            "job_type": j.get("job_type"),
            "scene_count": len(j.get("scenes", [])),
            "updated_at": j.get("updated_at"),
            "error": j.get("error"),
        }
        for j in jobs
    ]
    print(json.dumps({"root": str(q.root), "count": len(summary), "jobs": summary}, indent=2, ensure_ascii=False))
    return 0


def cmd_job_retry(args: argparse.Namespace) -> int:
    q = _queue(args)
    if args.scene_id:
        job = q.retry_scene(args.job_id, args.scene_id)
    else:
        job = q.retry_job(args.job_id)
    print(json.dumps({"job_id": job["job_id"], "status": job["status"], "updated_at": job["updated_at"]}, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="documentary_factory", description="Model-free documentary factory utilities")
    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser("validate-scene", help="Validate a SceneSpec JSON file")
    p_validate.add_argument("json", help="Path to SceneSpec JSON")
    p_validate.set_defaults(func=cmd_validate_scene)

    p_storyforge = sub.add_parser("to-storyforge", help="Convert SceneSpec/Project JSON to Storyforge script/shots/cues")
    p_storyforge.add_argument("project_json", help="Path to project or scene JSON")
    p_storyforge.add_argument("--out", required=True, help="Output directory for script.json, shots.json, cues.json")
    p_storyforge.set_defaults(func=cmd_to_storyforge)

    p_submit = sub.add_parser("job-submit", help="Create a job manifest from a project/scene JSON")
    p_submit.add_argument("project_json", help="Path to project or scene JSON")
    p_submit.add_argument("--jobs-root", default=DEFAULT_JOBS_ROOT, help=f"Jobs directory (default: {DEFAULT_JOBS_ROOT})")
    p_submit.set_defaults(func=cmd_job_submit)

    p_status = sub.add_parser("job-status", help="Show job manifest status")
    p_status.add_argument("job_id", help="Job ID")
    p_status.add_argument("--jobs-root", default=DEFAULT_JOBS_ROOT, help=f"Jobs directory (default: {DEFAULT_JOBS_ROOT})")
    p_status.add_argument("--recover-stale", action="store_true", help="Run crash recovery before reading")
    p_status.add_argument("--stale-seconds", type=int, default=3600, help="Stale running threshold for recovery")
    p_status.set_defaults(func=cmd_job_status)

    p_list = sub.add_parser("job-list", help="List job manifests")
    p_list.add_argument("--status", default=None, help="Filter by job status")
    p_list.add_argument("--jobs-root", default=DEFAULT_JOBS_ROOT, help=f"Jobs directory (default: {DEFAULT_JOBS_ROOT})")
    p_list.add_argument("--recover-stale", action="store_true", help="Run crash recovery before listing")
    p_list.add_argument("--stale-seconds", type=int, default=3600, help="Stale running threshold for recovery")
    p_list.set_defaults(func=cmd_job_list)

    p_retry = sub.add_parser("job-retry", help="Retry a failed scene or all retryable failed scenes in a job")
    p_retry.add_argument("job_id", help="Job ID")
    p_retry.add_argument("--scene-id", default=None, help="Specific scene ID to retry; omit to retry all retryable failed scenes")
    p_retry.add_argument("--jobs-root", default=DEFAULT_JOBS_ROOT, help=f"Jobs directory (default: {DEFAULT_JOBS_ROOT})")
    p_retry.set_defaults(func=cmd_job_retry)

    p_dash = sub.add_parser("dashboard", help="Run the local Part 3 dashboard (FastAPI + static UI)")
    p_dash.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    p_dash.add_argument("--port", type=int, default=8765, help="Port to bind (default: 8765)")
    p_dash.add_argument("--jobs-dir", default=None, help="Dashboard job manifest directory")
    p_dash.add_argument("--output-dir", default=None, help="Dashboard render output directory")
    p_dash.add_argument("--reload", action="store_true", help="Enable uvicorn auto-reload")
    p_dash.set_defaults(func=cmd_dashboard)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
