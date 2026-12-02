# Part 3 Dashboard (Minimal Local UI)

## Overview

A minimal, model-free local dashboard for the Documentary Factory. It provides a small FastAPI backend + static HTML/CSS/JS UI for creating render jobs, tracking job status, retrying failures, and inspecting output artifacts/QA summaries.

**No generative AI is used.** Rendering uses the existing deterministic `documentary_factory.integration.render_project` pipeline (Skia + ffmpeg) and file-based job manifests from `documentary_factory.jobs.queue`.

## Run

From the repo root:

```bash
# Option 1: module entry
python -m documentary_factory.dashboard --host 127.0.0.1 --port 8765

# Option 2: CLI command
python -m documentary_factory.cli dashboard --host 127.0.0.1 --port 8765
```

Optional arguments:

- `--jobs-dir` — job manifest directory (default: `output/dashboard_jobs`)
- `--output-dir` — render output base directory (default: `output/dashboard_renders`)
- `--reload` — uvicorn auto-reload for development

Environment variables (used when args not provided):

- `DF_DASHBOARD_HOST` (default `127.0.0.1`)
- `DF_DASHBOARD_PORT` (default `8765`)
- `DF_DASHBOARD_JOBS_DIR`
- `DF_DASHBOARD_OUTPUT_DIR`

Open: `http://127.0.0.1:8765/`

## UI Description

The dashboard is a single-page local UI with two main panels:

### 1) Create / Submit Render Job

- **Idea / brief**: free-text idea field stored in project metadata on submit.
- **Title**: project title; applied to the project JSON before submission.
- **Category**: loaded from `documentary_factory/templates/categories/*.json` via `TemplateRegistry`. Selecting a category shows description/variants.
- **Template variant**: variant options from the selected category.
- **Output dir (optional)**: override base output directory for the job.
- **Project / Scene JSON editor**: textarea for preview/editing the full project JSON. "Load Sample" loads `documentary_factory/examples/sample_project.json`. "Validate JSON" performs client-side JSON syntax check; full project validation runs on submit.
- **Submit Render Job**: validates project server-side, creates a file-based job manifest, and queues it for background rendering.

### 2) Jobs

- Lists jobs newest-first with status badge (`pending`, `running`, `completed`, `failed`).
- Shows job metadata: created/updated timestamps, category/variant, output directory.
- Shows error text when failed.
- Expandable **Artifacts / QA summary** details include:
  - `artifacts.output_dir`
  - `artifacts.output_video`
  - `artifacts.report_path`
  - `qa_summary` (parsed from `factory_demo_report.json` when available): project/title, scene count, duration, frames, render seconds, throughput, QA warning count, per-scene QA warning unions.
  - scene/job manifest state from the job queue.
- **Retry**: resets failed/completed job to pending and requeues it.
- **Refresh**: reloads job list; UI also auto-refreshes every 5 seconds.

## API Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/` | Dashboard HTML UI |
| GET | `/api/health` | Health check + configured dirs |
| GET | `/api/templates` | List category template summaries |
| GET | `/api/templates/{category_id}` | Full category template details |
| GET | `/api/sample-project` | Sample project JSON for editor |
| POST | `/api/jobs` | Create/submit render job |
| GET | `/api/jobs` | List jobs (newest first), enriched with artifact/QA summary |
| GET | `/api/jobs/{job_id}` | Job detail |
| POST | `/api/jobs/{job_id}/retry` | Retry failed/completed job |

### Submit payload

```json
{
  "idea": "optional idea text",
  "title": "optional title override",
  "category_id": "technology",
  "variant_id": "tech_explainer",
  "output_dir": "optional/output/dir",
  "project": { "...": "full project JSON object" }
}
```

`project_json` (string) is also accepted instead of `project`.

## Job/Render Behavior

- Jobs are stored as JSON manifests using `documentary_factory.jobs.queue.JobQueue`.
- A background worker thread (started on app startup) claims pending jobs and runs `render_project(...)`.
- Each submitted project is written as `project.json` inside the job output directory.
- On success, job payload stores `output_dir`, `output_video`, `report_path`, and `project_path`; status becomes `completed`.
- On failure, job status becomes `failed` and error details are stored in payload/error.
- Retry resets job/scenes to pending and clears previous completion/error timestamps.

## Dependencies

- Python packages: `fastapi`, `uvicorn` (installed/available in this environment)
- Existing render deps already used by factory: `skia-python`, `ffmpeg`/`ffprobe` on PATH
- No model APIs, no generative AI

## Limitations

- **Local single-process worker**: background rendering runs in a daemon thread inside the dashboard process; not a distributed queue.
- **No auth/multi-user controls**: intended for local use only.
- **No live log streaming**: UI polls job status; render logs are captured only as summarized error details on failure.
- **Full-project render granularity**: jobs track scene entries in manifest, but rendering is executed as a whole project via `render_project` (not per-scene resumable rendering).
- **Heavy render dependencies**: actual render jobs require Skia + ffmpeg; endpoint/UI smoke tests can pass even when render deps are unavailable, but render jobs will fail with dependency errors.
- **No cancel/pause**: jobs can be retried after completion/failure, but running jobs are not cancellable from UI.
- **Basic validation UX**: JSON syntax check is client-side; semantic validation is server-side on submit.
