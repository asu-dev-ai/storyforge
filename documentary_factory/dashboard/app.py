from __future__ import annotations

import json
import os
import threading
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from documentary_factory.core.validate import validate_project
from documentary_factory.jobs.queue import JobQueue, JobStatus, utc_now_iso
from documentary_factory.templates.registry import TemplateRegistry


def _repo_root() -> Path:
    # .../documentary_factory/dashboard/app.py -> repo root
    return Path(__file__).resolve().parents[2]


def _default_jobs_dir() -> Path:
    return Path(os.environ.get("DF_DASHBOARD_JOBS_DIR", _repo_root() / "output" / "dashboard_jobs")).resolve()


def _default_output_dir() -> Path:
    return Path(os.environ.get("DF_DASHBOARD_OUTPUT_DIR", _repo_root() / "output" / "dashboard_renders")).resolve()


def _safe_json_loads(text: str) -> Any:
    try:
        return json.loads(text)
    except Exception as e:
        raise ValueError(f"Invalid JSON: {e}") from e


def _summarize_report(report: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(report, dict):
        return None
    scene_reports = report.get("scene_reports") or []
    warning_count = 0
    scene_summaries = []
    for sr in scene_reports if isinstance(scene_reports, list) else []:
        if not isinstance(sr, dict):
            continue
        warnings = sr.get("qa_warnings_union") or []
        if isinstance(warnings, list):
            warning_count += len(warnings)
        scene_summaries.append(
            {
                "scene_id": sr.get("scene_id"),
                "duration_s": sr.get("duration_s"),
                "frames": sr.get("frames"),
                "render_seconds": sr.get("render_seconds"),
                "qa_warnings_union": warnings,
            }
        )
    return {
        "project_id": report.get("project_id"),
        "title": report.get("title"),
        "output_video": report.get("output_video"),
        "output_report": report.get("output_report"),
        "scene_count": report.get("scene_count"),
        "total_duration_s": report.get("total_duration_s"),
        "total_frames": report.get("total_frames"),
        "total_render_seconds": report.get("total_render_seconds"),
        "overall_fps_throughput": report.get("overall_fps_throughput"),
        "qa_warning_count": warning_count,
        "scenes": scene_summaries,
    }


def _load_report_summary(path: str | None) -> dict[str, Any] | None:
    if not path:
        return None
    p = Path(path)
    if not p.exists() or not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    return _summarize_report(data if isinstance(data, dict) else None)


def _enrich_job(job: dict[str, Any]) -> dict[str, Any]:
    out = dict(job)
    payload = out.get("payload") if isinstance(out.get("payload"), dict) else {}
    report_path = payload.get("report_path")
    out["qa_summary"] = _load_report_summary(report_path if isinstance(report_path, str) else None)
    artifacts = {
        "output_dir": payload.get("output_dir"),
        "output_video": payload.get("output_video"),
        "report_path": payload.get("report_path"),
    }
    out["artifacts"] = artifacts
    return out


class DashboardService:
    def __init__(self, jobs_dir: Path | None = None, output_dir: Path | None = None):
        self.jobs_dir = (jobs_dir or _default_jobs_dir()).resolve()
        self.output_dir = (output_dir or _default_output_dir()).resolve()
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.queue = JobQueue(self.jobs_dir)
        self.templates = TemplateRegistry()
        self._worker_lock = threading.Lock()
        self._worker_thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    def start_worker(self) -> None:
        with self._worker_lock:
            if self._worker_thread and self._worker_thread.is_alive():
                return
            self._stop_event.clear()
            self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True, name="df-dashboard-worker")
            self._worker_thread.start()

    def stop_worker(self) -> None:
        self._stop_event.set()
        t = self._worker_thread
        if t and t.is_alive():
            t.join(timeout=2)

    def _worker_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                job = self._claim_next_pending()
                if job is None:
                    self._stop_event.wait(1.0)
                    continue
                self._run_job(job["job_id"])
            except Exception:
                traceback.print_exc()
                self._stop_event.wait(1.0)

    def _claim_next_pending(self) -> dict[str, Any] | None:
        for job in self.queue.list_jobs():
            if job.get("status") == JobStatus.PENDING:
                # claim
                try:
                    return self.queue.set_job_status(job["job_id"], JobStatus.RUNNING)
                except Exception:
                    continue
        return None

    def _run_job(self, job_id: str) -> None:
        try:
            job = self.queue.get_job(job_id)
            payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
            project = payload.get("project")
            if not isinstance(project, dict):
                raise ValueError("Job payload missing project object")

            errors = validate_project(project)
            if errors:
                raise ValueError("Project validation failed: " + "; ".join(errors))

            out_dir = Path(payload.get("output_dir") or (self.output_dir / job_id)).resolve()
            out_dir.mkdir(parents=True, exist_ok=True)
            project_path = out_dir / "project.json"
            project_path.write_text(json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

            # mark single scene as running if present
            scenes = job.get("scenes") or []
            if isinstance(scenes, list):
                for s in scenes:
                    if isinstance(s, dict) and s.get("status") == "pending":
                        try:
                            self.queue.mark_scene_running(job_id, str(s.get("scene_id")))
                        except Exception:
                            pass

            # Import lazily so dashboard endpoints work even if heavy deps fail at import time.
            from documentary_factory.integration.render_project import render_project

            report = render_project(project_path, out_dir, out_dir / "factory_demo_report.json")

            # update payload with artifacts
            job = self.queue.get_job(job_id)
            payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
            payload.update(
                {
                    "output_dir": str(out_dir),
                    "output_video": report.get("output_video"),
                    "report_path": report.get("output_report"),
                    "project_path": str(project_path),
                }
            )
            job["payload"] = payload
            self.queue.save_job(job)

            # mark scenes completed
            job = self.queue.get_job(job_id)
            for s in job.get("scenes") or []:
                if isinstance(s, dict):
                    sid = str(s.get("scene_id"))
                    try:
                        self.queue.mark_scene_completed(job_id, sid, metadata={"output_video": report.get("output_video")})
                    except Exception:
                        pass

            job = self.queue.get_job(job_id)
            if job.get("status") != JobStatus.COMPLETED:
                self.queue.set_job_status(job_id, JobStatus.COMPLETED)
        except Exception as e:
            err = f"{e}\n{traceback.format_exc(limit=8)}"
            try:
                job = self.queue.get_job(job_id)
                for s in job.get("scenes") or []:
                    if isinstance(s, dict) and s.get("status") in ("pending", "running"):
                        try:
                            self.queue.mark_scene_failed(job_id, str(s.get("scene_id")), str(e))
                        except Exception:
                            pass
                job = self.queue.get_job(job_id)
                payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
                payload["error_detail"] = err[-4000:]
                job["payload"] = payload
                job["error"] = str(e)
                job["status"] = JobStatus.FAILED
                job["finished_at"] = utc_now_iso()
                self.queue.save_job(job)
            except Exception:
                traceback.print_exc()

    # ---- API operations ----

    def list_templates(self) -> list[dict[str, Any]]:
        return self.templates.summary()

    def get_template(self, category_id: str) -> dict[str, Any]:
        try:
            return self.templates.get(category_id)
        except KeyError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    def sample_project(self) -> dict[str, Any]:
        sample = _repo_root() / "documentary_factory" / "examples" / "sample_project.json"
        if sample.exists():
            return json.loads(sample.read_text(encoding="utf-8"))
        # minimal fallback
        return {
            "project_id": "sample_project",
            "title": "Sample Documentary",
            "scenes": [
                {
                    "scene_id": "scene_01",
                    "duration_s": 5.0,
                    "narration": "Sample narration.",
                    "background": "office",
                    "characters": [],
                    "objects": [],
                }
            ],
        }

    def create_job(self, body: dict[str, Any]) -> dict[str, Any]:
        project = body.get("project")
        project_json = body.get("project_json")
        if project is None and isinstance(project_json, str):
            project = _safe_json_loads(project_json)
        if not isinstance(project, dict):
            raise HTTPException(status_code=400, detail="Provide 'project' object or 'project_json' string")

        # Allow user to set idea/title/category in UI without manually editing JSON.
        title = body.get("title")
        idea = body.get("idea")
        category_id = body.get("category_id")
        variant_id = body.get("variant_id")
        if isinstance(title, str) and title.strip():
            project["title"] = title.strip()
        if isinstance(idea, str) and idea.strip():
            md = project.get("metadata") if isinstance(project.get("metadata"), dict) else {}
            md["idea"] = idea.strip()
            project["metadata"] = md
        if isinstance(category_id, str) and category_id.strip():
            md = project.get("metadata") if isinstance(project.get("metadata"), dict) else {}
            md["category_id"] = category_id.strip()
            if isinstance(variant_id, str) and variant_id.strip():
                md["variant_id"] = variant_id.strip()
            project["metadata"] = md

        errors = validate_project(project)
        if errors:
            raise HTTPException(status_code=400, detail={"message": "Project validation failed", "errors": errors})

        output_dir_raw = body.get("output_dir")
        if isinstance(output_dir_raw, str) and output_dir_raw.strip():
            base_out = Path(output_dir_raw).expanduser()
            if not base_out.is_absolute():
                base_out = (_repo_root() / base_out).resolve()
        else:
            base_out = self.output_dir

        job_payload = {
            "project": project,
            "category_id": category_id,
            "variant_id": variant_id,
            "idea": idea,
            "title": project.get("title"),
            "output_dir": str((base_out / f"job_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}").resolve()),
        }

        scene_ids = []
        for i, s in enumerate(project.get("scenes", []) or []):
            if isinstance(s, dict):
                scene_ids.append(str(s.get("scene_id") or f"scene_{i+1:03d}"))
        if not scene_ids:
            scene_ids = ["project_render"]

        job = self.queue.create_job(job_type="render_project", payload=job_payload, scenes=scene_ids)
        self.start_worker()
        return _enrich_job(job)

    def list_jobs(self) -> list[dict[str, Any]]:
        jobs = self.queue.list_jobs()
        jobs = [_enrich_job(j) for j in jobs]
        jobs.sort(key=lambda j: j.get("created_at", ""), reverse=True)
        return jobs

    def get_job(self, job_id: str) -> dict[str, Any]:
        try:
            job = self.queue.get_job(job_id)
        except FileNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        return _enrich_job(job)

    def retry_job(self, job_id: str) -> dict[str, Any]:
        try:
            job = self.queue.get_job(job_id)
        except FileNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

        if job.get("status") not in (JobStatus.FAILED, JobStatus.COMPLETED):
            raise HTTPException(status_code=400, detail="Only failed or completed jobs can be retried")

        # Reset job and scenes to pending for a clean rerun.
        job["status"] = JobStatus.PENDING
        job["error"] = None
        job.pop("finished_at", None)
        job.pop("started_at", None)
        scenes = []
        for s in job.get("scenes") or []:
            if isinstance(s, dict):
                s2 = dict(s)
                s2["status"] = "pending"
                s2["last_error"] = None
                s2.pop("completed_at", None)
                s2.pop("started_at", None)
                # keep attempts/max_retries as history; worker will increment on running mark
                scenes.append(s2)
        job["scenes"] = scenes
        payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
        payload.pop("error_detail", None)
        job["payload"] = payload
        saved = self.queue.save_job(job)
        self.start_worker()
        return _enrich_job(saved)


def create_app(jobs_dir: str | Path | None = None, output_dir: str | Path | None = None) -> FastAPI:
    service = DashboardService(
        jobs_dir=Path(jobs_dir) if jobs_dir else None,
        output_dir=Path(output_dir) if output_dir else None,
    )

    app = FastAPI(title="Documentary Factory Dashboard", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.service = service

    static_dir = Path(__file__).resolve().parent / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.on_event("startup")
    async def _startup() -> None:
        service.start_worker()

    @app.on_event("shutdown")
    async def _shutdown() -> None:
        service.stop_worker()

    @app.get("/", response_class=HTMLResponse)
    async def index() -> HTMLResponse:
        index_path = static_dir / "index.html"
        return HTMLResponse(index_path.read_text(encoding="utf-8"))

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "jobs_dir": str(service.jobs_dir), "output_dir": str(service.output_dir)}

    @app.get("/api/templates")
    async def list_templates() -> list[dict[str, Any]]:
        return service.list_templates()

    @app.get("/api/templates/{category_id}")
    async def get_template(category_id: str) -> dict[str, Any]:
        return service.get_template(category_id)

    @app.get("/api/sample-project")
    async def sample_project() -> dict[str, Any]:
        return service.sample_project()

    @app.post("/api/jobs")
    async def create_job(body: dict[str, Any]) -> dict[str, Any]:
        return service.create_job(body)

    @app.get("/api/jobs")
    async def list_jobs() -> list[dict[str, Any]]:
        return service.list_jobs()

    @app.get("/api/jobs/{job_id}")
    async def get_job(job_id: str) -> dict[str, Any]:
        return service.get_job(job_id)

    @app.post("/api/jobs/{job_id}/retry")
    async def retry_job(job_id: str) -> dict[str, Any]:
        return service.retry_job(job_id)

    return app


app = create_app()
