# Cloudflare Deployment (Frontend + Control Plane)

This repo has two Cloudflare deployables:

- **Static frontend**: `frontend/` (Cloudflare Pages)
- **Control-plane Worker API**: `cf-worker/` (Cloudflare Worker, Hono + TypeScript)

The Worker is a **control plane / job + plan metadata API**. It does **not** run heavy rendering (Skia, FFmpeg, Manim, OpenCV). Rendering stays in the existing Python pipeline and/or GitHub Actions/self-hosted runners/external render APIs.

## 1) Frontend (Cloudflare Pages)

### GitHub Actions auto-deploy

Workflow: `.github/workflows/deploy-cloudflare-pages.yml`

Required GitHub repo secrets (Settings -> Secrets and variables -> Actions):
- `CLOUDFLARE_API_TOKEN` - Cloudflare API token with Pages edit permissions
- `CLOUDFLARE_ACCOUNT_ID` - Cloudflare account ID

Optional repo variable:
- `CLOUDFLARE_PAGES_PROJECT` - Pages project name (defaults to `storyforge-factory`)

Trigger: push to `master` affecting `frontend/**` or manual workflow dispatch. The action runs:

```bash
wrangler pages deploy frontend --project-name=<project> --branch=<branch>
```

### Cloudflare Git native integration (alternative)

Cloudflare Dashboard -> Workers & Pages -> Create -> Pages -> Connect to Git. Select `asu-dev-ai/storyforge`.

Build settings:
- Framework preset: `None`
- Build command: empty
- Output directory: `frontend`

## 2) Worker control plane (Cloudflare Worker)

### What it provides

Endpoints:
- `GET /api/health` - health, storage mode, GitHub/AI config presence, limitations
- `GET /api/templates` - embedded template summary
- `POST /api/jobs` - create job metadata
- `GET /api/jobs` - list jobs, newest-first (`?limit=` default 20, max 100)
- `GET /api/jobs/:id` - get job
- `POST /api/jobs/:id/retry` - retry failed/cancelled/completed job within retry budget
- `POST /api/jobs/:id/cancel` - cancel a queued/running job (`{ok, job}`); best-effort GitHub run cancel
- `POST /api/jobs/:id/resume` - re-queue a failed/cancelled/queued job (`{ok, job}`); re-dispatches the render workflow
- `POST /api/jobs/:id/status` - authenticated/manual status update
- `POST /api/jobs/:id/dispatch` - trigger GitHub workflow dispatch for a job
- `POST /api/jobs/:id/render-dispatch` - dispatch GitHub workflow/repo action for heavy render; adds `plan_path`/`job_id`/`worker_url` inputs when resolvable
- `POST /api/generate/plan` - idea -> full content plan JSON (AI provider required)
- `POST /api/generate/scene-assets` - scene prompts -> image/audio/video requests; prompts+TODOs if media APIs missing
- `GET /api/plans` - list generated plans
- `GET /api/plans/:id` - get generated plan
- `GET /api/artifacts?plan_id=...` - list plan artifacts (empty list until R2 is bound)
- `GET /api/artifacts/download?key=...` - stream one artifact as an attachment
- `POST /api/artifacts/:plan_id` - upload an artifact (for the GitHub Actions render pipeline)
- `POST /api/github/commit-plan` - commit generated plan JSON to repo path via GitHub Contents API
- `GET /api/github/status` - safe GitHub config/capability status (no secrets)
- `POST /api/github/webhook` - receive GitHub webhook/status updates (optional signature verification)

### Local dev (no cloud resources required)

```bash
cd cf-worker
npm install
npm run check
npm run dev
```

`wrangler dev` runs the Worker locally. Without a KV binding, the Worker uses an **in-memory** job/plan store fallback. This is ephemeral and per-isolate; it is only for local/dev convenience.

Optional local secrets/vars: copy `.dev.vars.example` to `.dev.vars` (do not commit).

### Deploy via GitHub Actions

Workflow: `.github/workflows/deploy-cloudflare-worker.yml`

Required GitHub repo secrets:
- `CLOUDFLARE_API_TOKEN` - Cloudflare API token with Workers deploy permissions
- `CLOUDFLARE_ACCOUNT_ID` - Cloudflare account ID

Trigger: push to `master` affecting `cf-worker/**` or manual workflow dispatch. The workflow installs deps, runs `npm run check`, then runs `wrangler deploy` from `cf-worker/`.

### Manual deploy

```bash
cd cf-worker
npm install
npx wrangler login   # or set CLOUDFLARE_API_TOKEN/CLOUDFLARE_ACCOUNT_ID
npm run deploy
```

## 3) Bindings and storage

### KV (recommended for persistent job/plan metadata)

The Worker uses `JOBS_KV` when bound; otherwise in-memory fallback. Both jobs and plans use the same KV namespace with different key prefixes.

Create namespaces:

```bash
cd cf-worker
npx wrangler kv namespace create JOBS_KV
npx wrangler kv namespace create JOBS_KV --preview
```

Add the IDs to `cf-worker/wrangler.toml` and redeploy.

### Workers AI (optional)

For `AI_PROVIDER=workers-ai`, add an AI binding in `wrangler.toml`:

```toml
[ai]
binding = "AI"
```

### Artifacts (R2)

Key convention: **`plans/<plan_id>/<filename>`**. The routes auto-detect an `env.ASSETS` (R2) binding, which is **not configured yet** — the bucket does not exist.

**Works now (no binding):**
- `GET /api/artifacts?plan_id=...` answers `200 { "items": [] }` so the frontend shows its friendly empty state.
- `GET /api/artifacts/download?key=...` and `POST /api/artifacts/:plan_id` answer `404 { "error": "storage_not_configured" }`.

**Turns on after the bucket exists:**
1. `npx wrangler r2 bucket create storyforge-assets`
2. Add to `cf-worker/wrangler.toml` and redeploy (`npm run deploy` or push to `master`):

   ```toml
   [[r2_buckets]]
   binding = "ASSETS"
   bucket_name = "storyforge-assets"
   ```

- The list route then returns objects under `plans/<plan_id>/` as `{ key, type, name, size, content_type, url, created_at }` (`type` inferred from the extension; `url` points at `/api/artifacts/download?key=...`).
- The download route streams the object with `Content-Type`, `Content-Disposition: attachment` and `Content-Length`, validating the key (must start with `plans/`, no `..`).
- The upload route stores raw bodies (`?name=final.mp4`) or multipart `file` fields. Set the optional Worker secret `ARTIFACT_UPLOAD_TOKEN` to require header `x-storyforge-token` (not synced by the deploy workflow yet — `npx wrangler secret put ARTIFACT_UPLOAD_TOKEN` manually); with no secret set the endpoint accepts any caller, so set it before exposing the Worker.

### D1 (optional alternative)

A D1 binding example is included in `wrangler.toml` comments. The current implementation uses KV/in-memory; D1 would require a small store implementation and schema migration.

## 4) Worker secrets / config

Set secrets with Wrangler (never commit secrets):

```bash
cd cf-worker
npx wrangler secret put GITHUB_TOKEN
npx wrangler secret put GITHUB_WEBHOOK_SECRET
npx wrangler secret put API_AUTH_TOKEN
npx wrangler secret put OPENROUTER_API_KEY
npx wrangler secret put NVIDIA_API_KEY
npx wrangler secret put AI_API_KEY
# optional media provider keys
npx wrangler secret put IMAGE_API_KEY
npx wrangler secret put AUDIO_API_KEY
```

| Name | Required | Purpose |
|---|---:|---|
| `CLOUDFLARE_API_TOKEN` | deploy | GitHub Actions/CLI deploy auth (GitHub secret, not Worker secret) |
| `CLOUDFLARE_ACCOUNT_ID` | deploy | Cloudflare account for deploy (GitHub secret) |
| `GITHUB_TOKEN` | for GitHub ops | GitHub PAT/fine-grained token used for workflow dispatch and repo contents API |
| `GITHUB_WEBHOOK_SECRET` | optional | HMAC SHA-256 secret for verifying `X-Hub-Signature-256` on `/api/github/webhook` |
| `API_AUTH_TOKEN` | optional | Bearer token protecting write endpoints |
| `OPENROUTER_API_KEY` | for OpenRouter | OpenRouter chat completions API key |
| `NVIDIA_API_KEY` | for NVIDIA NIM | NVIDIA NIM/OpenAI-compatible API key |
| `AI_API_KEY` | for generic OpenAI-compatible | Generic provider API key (used with `AI_BASE_URL`) |
| `IMAGE_API_KEY` | optional | External image generation provider key; if missing, scene-assets returns prompts/TODOs |
| `AUDIO_API_KEY` | optional | External audio/TTS provider key; if missing, scene-assets returns prompts/TODOs |
| `ARTIFACT_UPLOAD_TOKEN` | optional | When set, `POST /api/artifacts/:plan_id` requires header `x-storyforge-token`; not synced by the deploy workflow yet (set manually with `wrangler secret put`) |

Non-secret vars in `wrangler.toml` / dashboard:
- `ENVIRONMENT` - environment label
- `CORS_ORIGIN` - CORS origin, default `*`
- `GITHUB_REPO` - default `owner/repo`, e.g. `asu-dev-ai/storyforge`
- `GITHUB_WORKFLOW` - default workflow file/name for dispatch, e.g. `factory-render.yml`
- `WORKER_URL` - public base URL of this Worker; default status-callback target for `render-dispatch`
- `AI_PROVIDER` - `openrouter` | `nvidia` | `workers-ai` | `openai-compatible`
- `AI_MODEL` - default model override
- `OPENROUTER_BASE_URL` - default `https://openrouter.ai/api/v1`
- `NVIDIA_BASE_URL` - default `https://integrate.api.nvidia.com/v1`
- `AI_BASE_URL` - generic OpenAI-compatible base URL
- `IMAGE_API_BASE_URL` / `AUDIO_API_BASE_URL` - optional external media provider base URLs

## 5) GitHub connection flow

### A) Worker -> GitHub (trigger render/workflow)

Use `POST /api/jobs/:id/dispatch` or `POST /api/jobs/:id/render-dispatch`.

Requirements:
- Worker secret `GITHUB_TOKEN` with Actions workflow dispatch permission for the target repo.
- `GITHUB_REPO` and workflow file configured (or passed in request).

The target workflow should accept `job_id` and `job_type` inputs. `POST /api/jobs/:id/render-dispatch` additionally sends `plan_path` and `worker_url` when they can be resolved, so a render workflow must declare all four (GitHub rejects undeclared inputs with 422). See section 6.

### B) Worker -> GitHub (commit generated plan)

Use `POST /api/github/commit-plan` with `plan_id`. The Worker commits JSON to `content/plans/<id>.json` by default using the GitHub Contents API. Requires `GITHUB_TOKEN` with contents write permission.

### C) GitHub -> Worker (status updates)

Two supported patterns:

1. **GitHub webhook** to `POST /api/github/webhook`
   - Configure a GitHub repo webhook pointing to the Worker URL.
   - Content type: `application/json`.
   - Secret: same value as Worker `GITHUB_WEBHOOK_SECRET` (recommended).
   - Events: at minimum `Workflow runs` (or send custom payloads).
   - The Worker verifies `X-Hub-Signature-256` when secret is configured.

2. **Direct authenticated callback** from GitHub Actions to `POST /api/jobs/:id/status`
   - Store `API_AUTH_TOKEN` as a GitHub Actions secret.
   - Workflow step calls Worker with Bearer token and status payload.

## 6) Plan -> GitHub render -> status callback

Exact end-to-end flow: the Worker plans, GitHub Actions renders, the status returns to the Worker.

```
POST /api/generate/plan            -> ContentPlan stored in KV
POST /api/github/commit-plan       -> content/plans/<plan_id>.json committed to the repo
POST /api/jobs                     -> job record (status: queued)
POST /api/jobs/<id>/render-dispatch-> GitHub workflow_dispatch(render-content-plan.yml)
GitHub Actions                     -> plan_to_project -> render_project -> artifact final-video-<id>
GitHub Actions                     -> POST <worker_url>/api/jobs/<id>/status  (best effort)
Worker KV                          <- job status updated
```

### 1) Inputs the dispatch sends

`POST /api/jobs/<id>/render-dispatch` accepts an optional body:

```json
{ "plan_path": "content/plans/plan_....json", "worker_url": "https://storyforge-control-plane.<account>.workers.dev" }
```

| Input | Resolution order | When missing |
|---|---|---|
| `plan_path` | request body -> `job.payload.plan_path` -> `content/plans/<plan_id>.json` (plan id from body or `job.metadata.plan_id`) | input omitted from the dispatch |
| `worker_url` | request body -> `WORKER_URL` var in `wrangler.toml` | input omitted; workflow skips the callback |
| `job_id` | job id (always sent) | - |
| `job_type` | job type (always sent) | - |

On success the job becomes `queued` and KV metadata records `plan_path`, `worker_url`, `dispatch_inputs`, `dispatched_at`; on failure the endpoint answers HTTP 502 with `metadata.render_dispatch_error`. The response also echoes the exact `inputs` that were sent.

Target the plan renderer by passing `{"workflow": "render-content-plan.yml"}` (or by setting `GITHUB_WORKFLOW`); without it the dispatch falls back to `factory-render.yml`. `ref` defaults to `master`.

> **GitHub rejects inputs a workflow does not declare** (422 `Unexpected inputs provided`). `.github/workflows/render-content-plan.yml` declares `plan_path`, `job_id`, `job_type` and `worker_url`. Any other target workflow must declare them too, or the dispatch fails.

### 2) What the workflow does

`.github/workflows/render-content-plan.yml` (`workflow_dispatch` inputs: `plan_path`, `job_id`, `worker_url`, `job_type`):

1. Checkout + Python 3.11.
2. Install `ffmpeg libegl1 libgl1 libgles2 libfontconfig1 libglib2.0-0` and `skia-python pillow numpy soundfile opencv-python-headless` (same set as `documentary-factory-demo.yml`).
3. Fail fast if `plan_path` is empty or the file is not in the repo at the dispatched ref.
4. `python -m documentary_factory.integration.plan_to_project --plan "$PLAN_PATH" --out build/content_plan_project.json` - maps `scenes[]` (`id`, `duration_seconds`, `narration`, `on_screen_text`, `visual_prompt`, `sfx_music_cue`) plus `seo`/`captions` into a SceneSpec project, fills defaults for missing fields (recorded in `metadata.conversion_notes`), and validates the result with `documentary_factory.core.validate` before writing.
5. `python -m documentary_factory.integration.render_project --project build/content_plan_project.json --output-dir render_output --report render_output/content_plan_report.json` - model-free Skia + ffmpeg render with SRT subtitles and QA gates.
6. Upload artifact **`final-video-<job_id>`** = `render_output/content_plan.mp4`, `content_plan.srt`, `content_plan_report.json` (`if-no-files-found: error`).
7. Best-effort callbacks through `.github/scripts/report_job_status.sh`: `{"status":"running"}` before converting, then (always, even on failure) `{"status":"completed"}` or `{"status":"failed"}` with `github.run_id`/`run_url` and `metadata` (`artifact`, `plan_path`, `output_video`, `qa_passed`).

### 3) What the Worker stores

`POST /api/jobs/:id/status` merges the callback into the KV job record: `status`, `started_at`/`finished_at`, `error`, `github.run_id`/`run_url`, and `metadata`. Set `API_AUTH_TOKEN` on the Worker **and** as a GitHub Actions secret of the same name; otherwise the callback gets 401 (tolerated, see below).

### 4) Manual smoke test (no AI provider needed)

Uses the committed fixture `content/plans/sample-plan.json`:

```bash
gh workflow run render-content-plan.yml --ref master \
  -f plan_path=content/plans/sample-plan.json \
  -f job_id=job_local_smoke \
  -f worker_url=https://storyforge-control-plane.asifaliasmr05.workers.dev
```

### Honest limits

- **Same ref**: the plan must be committed on the branch the Worker dispatches (default `master`); otherwise the run fails at "Check plan file".
- **No callback configuration = no callback**: without `worker_url`/`WORKER_URL` nothing is posted and the job stays `queued` until a webhook or a manual status update.
- **The callback is best effort** and never changes the workflow result: 401 (token missing/mismatched), 404 (job id not in storage, e.g. the in-memory store restarted between dispatch and callback) and network errors are logged and tolerated by `report_job_status.sh`.
- **The render is model-free**: no TTS, image or music generation. `narration` becomes a burned-in caption plus SRT; audio is silence plus synthetic SFX cues. There is no voice-over track.
- **`qa_passed` is measured**, taken from the QA report (duration, resolution, black-frame, contrast). A missing report yields an empty value, never `true`.
- **Dispatch does not execute anything by itself** - GitHub runs the workflow only if the file exists on the dispatched ref, and heavy rendering still depends on GitHub-hosted runner time (60-minute job timeout here).
- **Converter vs renderer dependencies differ**: `plan_to_project` needs only the stdlib + `documentary_factory.core`; `render_project` needs Skia/ffmpeg/OpenCV.

## 7) Frontend <-> Worker connection

`frontend/app.js` supports a configurable API base URL:
- Empty base URL = same-origin `/api/*` (useful behind Pages/Worker routing/proxy)
- Explicit base URL = cross-origin Worker URL (CORS enabled by Worker)

Config can be set in UI, saved in localStorage, or passed as `?api=https://...`.

The frontend now includes a "Generate Plan" form that calls `POST /api/generate/plan` and renders plan sections/JSON.

## 8) Limitations / honesty

- **No heavy rendering on Worker**. Skia/Pillow/FFmpeg/Manim/OpenCV rendering is too heavy for Worker runtime; Worker stores job/plan metadata and orchestrates status/dispatch.
- **No fake media generation**. `POST /api/generate/scene-assets` returns prompts and provider TODOs when image/audio API keys are not configured.
- **AI provider secrets required**. `POST /api/generate/plan` requires a configured AI provider (OpenRouter, NVIDIA NIM, Workers AI binding, or generic OpenAI-compatible API key+base URL).
- **In-memory fallback is ephemeral**. Without `JOBS_KV`, jobs/plans are lost on isolate restart/redeploy. Use KV for persistence.
- **KV index is simple**. Job/plan listing uses simple index keys; suitable for small control-plane usage, not high-concurrency production queueing.
- **GitHub dispatch is control-plane only**. Dispatch triggers a workflow; you still need a workflow/runner that performs rendering and reports status back.
- **Webhook matching is best-effort**. Include `job_id` in workflow/job naming or payload for reliable correlation.
- **Auth is optional but recommended**. Set `API_AUTH_TOKEN` before exposing write endpoints publicly.
- **No secrets in repo**. Keep `cf api.txt`, `.dev.vars`, tokens, and API keys out of git.
