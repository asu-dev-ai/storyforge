# Jobs

Simple file-based job manifests. No background daemon. Default root: `.factory/jobs/`.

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

## Crash Recovery

`JobQueue.recover_stale_jobs(stale_after_seconds=3600)` marks stale `running` scenes/jobs as `failed` with a `stale_running` error. If scene attempts are still within `max_retries`, the scene can be retried.

## CLI

```bash
python -m documentary_factory.cli job-submit documentary_factory/examples/sample_project.json --jobs-root .factory/jobs
python -m documentary_factory.cli job-list --jobs-root .factory/jobs
python -m documentary_factory.cli job-status <job_id> --jobs-root .factory/jobs
python -m documentary_factory.cli job-retry <job_id> --scene-id scene_01_office --jobs-root .factory/jobs
python -m documentary_factory.cli job-retry <job_id> --jobs-root .factory/jobs
```

## Python Usage

```python
from documentary_factory.jobs import JobQueue

q = JobQueue("./.factory/jobs")
job = q.create_job(job_type="documentary", payload={"topic": "AI"}, scenes=["s01", "s02"])

q.mark_scene_running(job["job_id"], "s01")
q.mark_scene_completed(job["job_id"], "s01", metadata={"output": "scene1.mp4"})

q.mark_scene_running(job["job_id"], "s02")
q.mark_scene_failed(job["job_id"], "s02", "render timeout")

if q.can_retry_scene(job["job_id"], "s02"):
    q.retry_scene(job["job_id"], "s02")

# crash recovery
q.recover_stale_jobs(stale_after_seconds=3600)
```

Manifests are stored as `<job_id>.json` in the queue root directory.