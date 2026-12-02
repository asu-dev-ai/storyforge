# Jobs

Simple file-based job manifests. No background daemon.

## Statuses

Job statuses: `pending`, `running`, `completed`, `failed`.

Scene statuses: `pending`, `running`, `completed`, `failed`, `skipped`.

## Scene Retry Metadata

Each scene entry includes:
- `scene_id`
- `status`
- `attempts` (incremented when marked running)
- `max_retries`
- `last_error`
- `started_at`, `completed_at`, `updated_at`
- `metadata`

## Usage

```python
from documentary_factory.jobs import JobQueue

q = JobQueue("./.jobs")
job = q.create_job(job_type="documentary", payload={"topic": "AI"}, scenes=["s01", "s02"])

q.mark_scene_running(job["job_id"], "s01")
q.mark_scene_completed(job["job_id"], "s01", metadata={"output": "scene1.mp4"})

q.mark_scene_running(job["job_id"], "s02")
q.mark_scene_failed(job["job_id"], "s02", "render timeout")

if q.can_retry_scene(job["job_id"], "s02"):
    q.retry_scene(job["job_id"], "s02")
```

Manifests are stored as `<job_id>.json` in the queue root directory.
