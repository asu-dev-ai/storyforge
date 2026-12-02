"""Simple file-based job queue/manifests.

No background daemon. Jobs are JSON files on disk. Each job can contain scene-level
retry metadata for granular recovery.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from uuid import uuid4


JOB_STATUSES = ("pending", "running", "completed", "failed")
SCENE_STATUSES = ("pending", "running", "completed", "failed", "skipped")


class JobQueueError(ValueError):
    """Raised for invalid job/scene operations."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts or not isinstance(ts, str):
        return None
    try:
        if ts.endswith("Z"):
            ts = ts[:-1] + "+00:00"
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    tmp.replace(path)


def _read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise JobQueueError(f"Job manifest must be a JSON object: {path}")
    return data


def _normalize_status(status: str, allowed: Iterable[str], label: str) -> str:
    value = str(status).lower().strip()
    allowed_set = set(allowed)
    if value not in allowed_set:
        raise JobQueueError(f"Invalid {label} status '{status}'. Allowed: {', '.join(sorted(allowed_set))}")
    return value


@dataclass
class SceneState:
    scene_id: str
    status: str = "pending"
    attempts: int = 0
    max_retries: int = 2
    last_error: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    updated_at: str | None = None
    metadata: dict[str, Any] | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SceneState":
        if not isinstance(data, dict):
            raise JobQueueError("Scene entry must be an object")
        scene_id = str(data.get("scene_id", "")).strip()
        if not scene_id:
            raise JobQueueError("Scene entry missing scene_id")
        return cls(
            scene_id=scene_id,
            status=_normalize_status(data.get("status", "pending"), SCENE_STATUSES, "scene"),
            attempts=int(data.get("attempts", 0)),
            max_retries=int(data.get("max_retries", 2)),
            last_error=data.get("last_error"),
            started_at=data.get("started_at"),
            completed_at=data.get("completed_at"),
            updated_at=data.get("updated_at"),
            metadata=data.get("metadata") if isinstance(data.get("metadata"), dict) else {},
        )

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if d.get("metadata") is None:
            d["metadata"] = {}
        return d


@dataclass
class JobManifest:
    job_id: str
    status: str
    created_at: str
    updated_at: str
    job_type: str = "documentary"
    payload: dict[str, Any] | None = None
    scenes: list[dict[str, Any]] | None = None
    error: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "JobManifest":
        job_id = str(data.get("job_id", "")).strip()
        if not job_id:
            raise JobQueueError("Job manifest missing job_id")
        return cls(
            job_id=job_id,
            status=_normalize_status(data.get("status", "pending"), JOB_STATUSES, "job"),
            created_at=str(data.get("created_at") or utc_now_iso()),
            updated_at=str(data.get("updated_at") or utc_now_iso()),
            job_type=str(data.get("job_type", "documentary")),
            payload=data.get("payload") if isinstance(data.get("payload"), dict) else {},
            scenes=data.get("scenes") if isinstance(data.get("scenes"), list) else [],
            error=data.get("error"),
        )

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["payload"] = d.get("payload") or {}
        d["scenes"] = d.get("scenes") or []
        if isinstance(d["scenes"], dict):
            d["scenes"] = list(d["scenes"].values())
        return d


class JobStatus:
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class JobQueue:
    """File-based job manifest queue."""

    def __init__(self, root: str | Path = ".factory/jobs"):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _job_path(self, job_id: str) -> Path:
        safe = "".join(c for c in str(job_id) if c.isalnum() or c in ("-", "_"))
        if not safe:
            raise JobQueueError("Invalid job_id")
        return self.root / f"{safe}.json"

    def create_job(
        self,
        *,
        job_type: str = "documentary",
        payload: dict[str, Any] | None = None,
        scenes: list[dict[str, Any] | str] | None = None,
        job_id: str | None = None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        jid = job_id or f"job_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{uuid4().hex[:8]}"
        scene_entries: list[dict[str, Any]] = []
        for i, scene in enumerate(scenes or []):
            if isinstance(scene, str):
                scene_data = {"scene_id": scene}
            elif isinstance(scene, dict):
                scene_data = dict(scene)
            else:
                raise JobQueueError("Each scene must be a dict or string scene_id")
            scene_data.setdefault("scene_id", f"scene_{i+1:03d}")
            scene_data.setdefault("status", "pending")
            scene_data.setdefault("attempts", 0)
            scene_data.setdefault("max_retries", 2)
            scene_data.setdefault("updated_at", now)
            scene_entries.append(SceneState.from_dict(scene_data).to_dict())

        manifest = JobManifest(
            job_id=jid,
            status=JobStatus.PENDING,
            created_at=now,
            updated_at=now,
            job_type=job_type,
            payload=payload or {},
            scenes=scene_entries,
            error=None,
        )
        path = self._job_path(jid)
        if path.exists():
            raise JobQueueError(f"Job already exists: {jid}")
        data = manifest.to_dict()
        _atomic_write_json(path, data)
        return data

    def get_job(self, job_id: str) -> dict[str, Any]:
        path = self._job_path(job_id)
        if not path.exists():
            raise FileNotFoundError(f"Job not found: {job_id}")
        return JobManifest.from_dict(_read_json(path)).to_dict()

    def list_jobs(self, status: str | None = None) -> list[dict[str, Any]]:
        jobs = []
        for path in sorted(self.root.glob("*.json")):
            try:
                job = JobManifest.from_dict(_read_json(path)).to_dict()
            except Exception:
                continue
            if status is None or job["status"] == _normalize_status(status, JOB_STATUSES, "job"):
                jobs.append(job)
        jobs.sort(key=lambda j: j.get("created_at", ""))
        return jobs

    def save_job(self, job: dict[str, Any]) -> dict[str, Any]:
        manifest = JobManifest.from_dict(job)
        manifest.updated_at = utc_now_iso()
        data = manifest.to_dict()
        _atomic_write_json(self._job_path(manifest.job_id), data)
        return data

    def update_job(self, job_id: str, **changes: Any) -> dict[str, Any]:
        job = self.get_job(job_id)
        for k, v in changes.items():
            if k == "status":
                job["status"] = _normalize_status(v, JOB_STATUSES, "job")
            elif k == "payload" and isinstance(v, dict):
                payload = dict(job.get("payload") or {})
                payload.update(v)
                job["payload"] = payload
            elif k in {"error", "job_type", "finished_at", "started_at"}:
                job[k] = v
            else:
                job[k] = v
        return self.save_job(job)

    def set_job_status(self, job_id: str, status: str, error: str | None = None) -> dict[str, Any]:
        job = self.get_job(job_id)
        job["status"] = _normalize_status(status, JOB_STATUSES, "job")
        job["error"] = error
        if status == JobStatus.RUNNING and not job.get("started_at"):
            job["started_at"] = utc_now_iso()
        if status in (JobStatus.COMPLETED, JobStatus.FAILED):
            job["finished_at"] = utc_now_iso()
        return self.save_job(job)

    def _find_scene_index(self, job: dict[str, Any], scene_id: str) -> int:
        for i, scene in enumerate(job.get("scenes", [])):
            if isinstance(scene, dict) and scene.get("scene_id") == scene_id:
                return i
        raise JobQueueError(f"Scene '{scene_id}' not found in job '{job.get('job_id')}'")

    def update_scene(self, job_id: str, scene_id: str, **changes: Any) -> dict[str, Any]:
        job = self.get_job(job_id)
        idx = self._find_scene_index(job, scene_id)
        scene = SceneState.from_dict(job["scenes"][idx]).to_dict()
        scene.update(changes)
        if "status" in changes:
            scene["status"] = _normalize_status(scene["status"], SCENE_STATUSES, "scene")
        scene["updated_at"] = utc_now_iso()
        job["scenes"][idx] = SceneState.from_dict(scene).to_dict()
        return self.save_job(job)

    def mark_scene_running(self, job_id: str, scene_id: str) -> dict[str, Any]:
        job = self.get_job(job_id)
        idx = self._find_scene_index(job, scene_id)
        scene = SceneState.from_dict(job["scenes"][idx]).to_dict()
        scene["status"] = "running"
        scene["attempts"] = int(scene.get("attempts", 0)) + 1
        scene["started_at"] = utc_now_iso()
        scene["updated_at"] = utc_now_iso()
        scene["last_error"] = None
        job["scenes"][idx] = scene
        if job.get("status") == JobStatus.PENDING:
            job["status"] = JobStatus.RUNNING
            job["started_at"] = job.get("started_at") or utc_now_iso()
        return self.save_job(job)

    def mark_scene_completed(self, job_id: str, scene_id: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        changes: dict[str, Any] = {
            "status": "completed",
            "completed_at": utc_now_iso(),
            "last_error": None,
        }
        if metadata:
            job = self.get_job(job_id)
            idx = self._find_scene_index(job, scene_id)
            existing = SceneState.from_dict(job["scenes"][idx]).to_dict()
            md = dict(existing.get("metadata") or {})
            md.update(metadata)
            changes["metadata"] = md
        self.update_scene(job_id, scene_id, **changes)
        return self._refresh_job_status(job_id)

    def mark_scene_failed(self, job_id: str, scene_id: str, error: str) -> dict[str, Any]:
        self.update_scene(
            job_id,
            scene_id,
            status="failed",
            last_error=str(error),
            completed_at=utc_now_iso(),
        )
        return self._refresh_job_status(job_id)

    def can_retry_scene(self, job_id: str, scene_id: str) -> bool:
        job = self.get_job(job_id)
        idx = self._find_scene_index(job, scene_id)
        scene = SceneState.from_dict(job["scenes"][idx])
        return scene.status == "failed" and scene.attempts <= scene.max_retries

    def retry_scene(self, job_id: str, scene_id: str) -> dict[str, Any]:
        job = self.get_job(job_id)
        idx = self._find_scene_index(job, scene_id)
        scene = SceneState.from_dict(job["scenes"][idx]).to_dict()
        if scene["status"] != "failed":
            raise JobQueueError(f"Scene '{scene_id}' is not failed; cannot retry")
        if int(scene.get("attempts", 0)) > int(scene.get("max_retries", 0)):
            raise JobQueueError(
                f"Scene '{scene_id}' exceeded max_retries ({scene.get('attempts')}>{scene.get('max_retries')})"
            )
        scene["status"] = "pending"
        scene["updated_at"] = utc_now_iso()
        scene["last_error"] = None
        job["scenes"][idx] = scene
        job["status"] = JobStatus.RUNNING
        job["error"] = None
        job.pop("finished_at", None)
        return self.save_job(job)

    def retry_job(self, job_id: str) -> dict[str, Any]:
        """Retry all failed scenes that are within retry budget."""
        job = self.get_job(job_id)
        changed = False
        for i, s in enumerate(job.get("scenes", [])):
            scene = SceneState.from_dict(s).to_dict()
            if scene["status"] == "failed" and int(scene.get("attempts", 0)) <= int(scene.get("max_retries", 0)):
                scene["status"] = "pending"
                scene["last_error"] = None
                scene["updated_at"] = utc_now_iso()
                job["scenes"][i] = scene
                changed = True
        if not changed and job.get("status") == JobStatus.FAILED:
            if not job.get("scenes"):
                job["status"] = JobStatus.PENDING
                job["error"] = None
                job.pop("finished_at", None)
                return self.save_job(job)
            raise JobQueueError("No retryable failed scenes found")
        job["status"] = JobStatus.RUNNING if any(s.get("status") in ("running", "completed") for s in job.get("scenes", [])) else JobStatus.PENDING
        if any(s.get("status") == "pending" for s in job.get("scenes", [])) and job["status"] != JobStatus.PENDING:
            job["status"] = JobStatus.RUNNING
        job["error"] = None
        job.pop("finished_at", None)
        return self.save_job(job)

    def recover_stale_jobs(self, stale_after_seconds: int = 3600) -> list[dict[str, Any]]:
        """Mark stale running jobs/scenes as failed/retryable (crash recovery)."""
        now = datetime.now(timezone.utc)
        recovered: list[dict[str, Any]] = []
        for job in self.list_jobs():
            changed = False
            job_status = job.get("status")
            scenes = job.get("scenes", [])
            for i, s in enumerate(scenes):
                scene = SceneState.from_dict(s).to_dict()
                if scene.get("status") != "running":
                    continue
                ts = _parse_iso(scene.get("updated_at") or scene.get("started_at") or job.get("updated_at"))
                age = (now - ts).total_seconds() if ts else stale_after_seconds + 1
                if age >= stale_after_seconds:
                    scene["status"] = "failed"
                    scene["last_error"] = f"stale_running: no update for {int(age)}s (crash recovery)"
                    scene["completed_at"] = utc_now_iso()
                    scene["updated_at"] = utc_now_iso()
                    scenes[i] = scene
                    changed = True
            if changed:
                job["scenes"] = scenes
                job["updated_at"] = utc_now_iso()
                self.save_job(job)
                recovered.append(self._refresh_job_status(job["job_id"]))
                continue

            if job_status == "running":
                ts = _parse_iso(job.get("updated_at") or job.get("started_at"))
                age = (now - ts).total_seconds() if ts else stale_after_seconds + 1
                any_running_scene = any(isinstance(s, dict) and s.get("status") == "running" for s in scenes)
                if age >= stale_after_seconds and not any_running_scene:
                    job["status"] = JobStatus.FAILED
                    job["error"] = f"stale_running: job had no progress for {int(age)}s (crash recovery)"
                    job["finished_at"] = utc_now_iso()
                    job["updated_at"] = utc_now_iso()
                    self.save_job(job)
                    recovered.append(self.get_job(job["job_id"]))
        return recovered

    def _refresh_job_status(self, job_id: str) -> dict[str, Any]:
        job = self.get_job(job_id)
        scenes = [SceneState.from_dict(s) for s in job.get("scenes", [])]
        if not scenes:
            return job
        statuses = [s.status for s in scenes]
        if any(s.status == "failed" and s.attempts > s.max_retries for s in scenes):
            job["status"] = JobStatus.FAILED
            job["error"] = "One or more scenes failed after max retries"
            job["finished_at"] = utc_now_iso()
        elif all(s in ("completed", "skipped") for s in statuses):
            job["status"] = JobStatus.COMPLETED
            job["error"] = None
            job["finished_at"] = utc_now_iso()
        elif any(s == "running" for s in statuses):
            job["status"] = JobStatus.RUNNING
        elif any(s == "failed" for s in statuses):
            job["status"] = JobStatus.FAILED
            job["error"] = "One or more scenes failed; retry may be possible"
            job["finished_at"] = utc_now_iso()
        elif any(s == "pending" for s in statuses):
            job["status"] = JobStatus.RUNNING if any(s in ("completed", "skipped") for s in statuses) else JobStatus.PENDING
        return self.save_job(job)
