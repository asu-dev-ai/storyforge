# Storyforge Cloudflare Worker Control Plane

This Worker is a **control-plane API** for Storyforge. It stores job and content-plan metadata, serves template summaries, generates prompt-engineered video content plans via configurable AI providers, and connects to GitHub for workflow dispatch/webhook status updates and plan commits.

> **Important:** Heavy rendering (Skia/Pillow/FFmpeg/Manim/OpenCV) does **not** run on Cloudflare Workers. Use the existing Python pipeline and GitHub Actions/self-hosted runners or external render APIs for actual rendering. Scene asset generation returns prompts/provider TODOs unless external media APIs are configured; no fake media generation is performed.

## Endpoints

| Method | Path | Auth | Purpose |
|---|---|---:|---|
| GET | `/api/health` | no | Health, storage mode, GitHub/AI config, voiceover providers, limitations |
| GET | `/api/templates` | no | Embedded template summaries |
| GET | `/api/voiceover/providers` | no | Static voiceover provider list (no secrets) |
| POST | `/api/jobs` | optional | Create job (`type`, `payload`, `max_retries`, optional `github`, `dispatch`) |
| GET | `/api/jobs` | no | List jobs, newest-first; `?limit=` (default 20, max 100) → `{ items: [...] }` |
| GET | `/api/jobs/:id` | no | Get job details |
| POST | `/api/jobs/:id/retry` | optional | Retry failed/cancelled/completed job |
| POST | `/api/jobs/:id/cancel` | optional | Cancel `queued`/`running` job → `{ ok, job }` (404 unknown, 409 otherwise); best-effort GitHub run cancel |
| POST | `/api/jobs/:id/resume` | optional | Re-queue `failed`/`cancelled`/`queued` job → `{ ok, job }` (404 unknown, 409 for running/completed); re-dispatches render workflow |
| POST | `/api/jobs/:id/status` | optional | Manual/status callback update |
| POST | `/api/jobs/:id/dispatch` | optional | Trigger GitHub `workflow_dispatch` for job |
| POST | `/api/jobs/:id/render-dispatch` | optional | Dispatch render workflow with `plan_path`/`job_id`/`worker_url` inputs |
| POST | `/api/generate/plan` | optional | Generate full video content plan from idea (AI provider) |
| POST | `/api/generate/scene-assets` | optional | Build scene image/audio/video requests; prompts+TODOs if media APIs missing |
| GET | `/api/plans` | no | List generated plans |
| GET | `/api/plans/:id` | no | Get generated plan |
| GET | `/api/artifacts?plan_id=` | no | List plan artifacts → `{ items: [...] }` (200 `{items:[]}` until R2 is bound) |
| GET | `/api/artifacts/download?key=` | no | Stream one artifact as an attachment (404 `storage_not_configured` without R2) |
| POST | `/api/artifacts/:plan_id` | token | Upload artifact for a plan (`?name=<file>` raw body or multipart `file`; 404 `storage_not_configured` without R2) |
| POST | `/api/github/commit-plan` | optional | Commit generated plan JSON to GitHub repo path |
| GET | `/api/github/status` | no | Safe GitHub config/capability status (no secrets) |
| POST | `/api/github/webhook` | signature | Receive GitHub webhook; optional HMAC verification |

Auth: if `API_AUTH_TOKEN` is set, write endpoints require `Authorization: Bearer <token>`.

## Generate Plan request

`POST /api/generate/plan`

All fields are optional except `idea`.

```json
{
  "idea": "How coral reefs recover after bleaching",
  "duration_seconds": 90,
  "category": "science",
  "template_variant": "",
  "style_mode": "reference",
  "reference_notes": "muted archival palette, slow push-ins",
  "aspect_ratio": "9:16",
  "voiceover": { "language": "en", "provider": "fish-audio", "voice": "Ethan" },
  "platform": "youtube",
  "tone": "cinematic, hopeful",
  "seo_language": "English",
  "audience": "curious general audience",
  "language": "English",
  "provider": "openrouter",
  "model": "openai/gpt-4o-mini"
}
```

### Request fields

| Field | Type | Default | Notes |
|---|---|---|---|
| `idea` | string | **required** | The video idea (min length not enforced server-side) |
| `duration_seconds` | number | `60` | Clamped to **30..1200**; non-numeric falls back to `60` |
| `category` | string | `""` | `history` \| `technology` \| `business_finance` \| `science` \| `biography` (normalized to slug) or free text; drives visual-language hints in prompts |
| `template_variant` | string | `""` | Template/variant hint (free text) |
| `style_mode` | `"reference"` \| `"dynamic"` | `"dynamic"` | `reference` uses `reference_notes` as the style anchor |
| `reference_notes` | string | `""` | Style reference notes (used when `style_mode=reference`) |
| `aspect_ratio` | `"16:9"` \| `"9:16"` | `"16:9"` | Normalized; anything else becomes `16:9`. Injected into scene image prompts and `image_request.aspect_ratio` |
| `voiceover` | object | English/fish-audio | See below. `hi` is accepted but marked `coming_soon` — plan generation still succeeds |
| `platform` | string | `"youtube"` | Normalized to `youtube` \| `instagram` \| `tiktok` (free text containing e.g. "shorts"/"reels" maps accordingly); drives SEO limits |
| `tone` | string | `""` | Free text |
| `seo_language` | string | falls back to `language` | Language for the SEO package |
| `audience`, `language`, `goal`, `brand`, `callToAction`, `extraInstructions` | string | `""` | Legacy fields, unchanged |
| `provider`, `model` | string | auto | AI provider selection, unchanged |

**Voiceover normalization** (`src/voiceover.ts`):

- `{ "language": "en" }` (or omitted/unknown language) → `{ language:"en", provider:"fish-audio", voice:"Ethan", reference_id:"536d3a5e000945adb7038665781a4aca", model:"s2.1-pro-free", status:"available" }`. Accepts aliases `english`/`fish_audio`/`ethan`.
- `{ "language": "hi" }` (or `hindi`) → `{ language:"hi", status:"coming_soon" }` — the plan is still generated; `generation_meta`/prompts note that synthesis is pending.

### Response shape

`201 { "ok": true, "plan": <ContentPlan> }` where the plan's `input` and `plan` both echo the config:

```json
{
  "plan": {
    "id": "plan_abc123",
    "status": "generated",
    "input": {
      "idea": "...",
      "duration_seconds": 90,
      "category": "science",
      "style_mode": "reference",
      "reference_notes": "...",
      "aspect_ratio": "9:16",
      "voiceover": { "language": "en", "provider": "fish-audio", "voice": "Ethan", "reference_id": "...", "model": "s2.1-pro-free", "status": "available" },
      "platform": "youtube",
      "tone": "...",
      "seo_language": "English",
      "provider": "openrouter",
      "model": "openai/gpt-4o-mini"
    },
    "plan": {
      "idea_summary": "...",
      "hook": "...",
      "title_options": ["..."],
      "duration_seconds": 90,
      "category": "science",
      "style_mode": "reference",
      "aspect_ratio": "9:16",
      "voiceover": { "language": "en", "provider": "fish-audio", "voice": "Ethan", "reference_id": "...", "model": "s2.1-pro-free", "status": "available" },
      "scenes": [ { "id": "scene_01", "index": 1, "duration_seconds": 15, "...": "..." } ],
      "seo": { "title": "...", "description": "...", "tags": [], "hashtags": [], "chapters": [] },
      "voiceover_script": "...",
      "captions": [],
      "generation_meta": {}
    },
    "provider": { "name": "openrouter", "model": "..." },
    "error": null
  }
}
```

The same object is returned by `GET /api/plans` and `GET /api/plans/:id` (all new fields persist in KV).

Prompt-side behavior (`src/prompt-engine.ts`):

- `duration_seconds` sets the scene budget (~1 scene per 15–30s) and chapter budget (~1 chapter per 2 minutes), both injected into the prompt's input block.
- `category` / `style_mode` / `reference_notes` inject category visual-language and style-adherence instructions into scene/image prompts.
- `aspect_ratio` injects 16:9 vs 9:16 framing instructions (safe areas, composition) into visual/image prompts and `image_request.aspect_ratio`.
- `voiceover` config (language/provider/voice/model/status) is embedded in the voiceover-script and assembly prompts; `coming_soon` languages are flagged as pending synthesis, never claimed as generated.
- `platform` sets SEO limits, which `coerceSeo` also enforces: **youtube** title ≤ 100 chars / description ≤ 5000 / 10–15 hashtags / chapters aligned to scenes; **instagram** ≤ 150 / ≤ 2200 / 8–15 hashtags / no chapters; **tiktok** ≤ 150 / ≤ 1500 / 3–6 hashtags / no chapters.
- The strict JSON schema now also requires `voiceover`, `aspect_ratio`, `category`, `style_mode`, `duration_seconds` at the top level; the server echoes the *request* values for these (model output is not trusted for config).

## Voiceover providers

`GET /api/voiceover/providers` — static public config, no secrets:

```json
[
  { "language": "en", "label": "English", "voice": "Ethan", "provider": "fish-audio", "status": "available", "model": "s2.1-pro-free" },
  { "language": "hi", "label": "Hindi", "status": "coming_soon" }
]
```

`GET /api/health` includes a compact `voiceover` summary (`count`, `available`, `coming_soon`, `default`).

## Scene asset requests

`POST /api/generate/scene-assets`

```json
{ "plan_id": "plan_...", "scene_ids": ["scene_01"] }
```

If `IMAGE_API_KEY`/`AUDIO_API_KEY` (or base URLs) are not configured, response includes `prompt_only` requests and provider TODOs. No fake media is generated.

## Job cancel / resume

`POST /api/jobs/<job_id>/cancel` — allowed from `queued` or `running`; sets `status: "cancelled"`, `cancelled_at`, `finished_at`, `updated_at`. Best effort: if the job has `github.run_id` (set by webhook/status callback) and `GITHUB_TOKEN` is configured, the Worker also calls `POST /repos/:owner/:repo/actions/runs/<run_id>/cancel`; GitHub errors are recorded as `metadata.cancel_dispatch_error` and **never** fail the endpoint. `404` unknown id, `409` when the job is already completed/failed/cancelled.

`POST /api/jobs/<job_id>/resume` — allowed from `failed`, `cancelled` or `queued`; sets `status: "queued"`, clears `error`, sets `resumed_at`, increments `metadata.resume_count`. For render jobs (`type: "render"` or any job with resolvable plan info) it re-dispatches the GitHub workflow with the same inputs as `/render-dispatch` (`plan_path`, `job_id`, `worker_url`, `job_type`). Dispatch failures are recorded as `metadata.dispatch_error` while the endpoint still answers `{ "ok": true, "job": ... }`. `404` unknown id, `409` when running/completed.

`GET /api/jobs?limit=20` — newest-first; `limit` defaults to 20 and is clamped to 100. If the KV job index is missing/corrupt the endpoint degrades to `{ "items": [] }` instead of erroring.

## Artifacts (R2 storage)

Storage is optional and **not enabled yet** — the R2 bucket does not exist, so `wrangler.toml` has no `[[r2_buckets]]` binding. The routes auto-detect the `env.ASSETS` binding and degrade:

| Route | Without R2 binding | With R2 binding |
|---|---|---|
| `GET /api/artifacts?plan_id=<id>` | `200 { "items": [] }` (frontend shows its empty state) | lists `plans/<plan_id>/` |
| `GET /api/artifacts/download?key=` | `404 { "error": "storage_not_configured" }` | streams the object as an attachment |
| `POST /api/artifacts/:plan_id` | `404 { "error": "storage_not_configured" }` | stores the object under `plans/<plan_id>/` |

**Key convention:** `plans/<plan_id>/<filename>` — flat per plan, no sub-directories (uploads are flattened to the basename).

**List item shape** (consumed by the frontend):

```json
{
  "key": "plans/plan_abc123/final.mp4",
  "type": "video",
  "name": "final.mp4",
  "size": 12345678,
  "content_type": "video/mp4",
  "url": "/api/artifacts/download?key=plans%2Fplan_abc123%2Ffinal.mp4",
  "created_at": "2026-01-01T00:00:00.000Z"
}
```

`type` is inferred from the extension: `mp4/webm/mov` → video; `png/jpg/jpeg/webp/gif` → image; `mp3/wav/ogg/m4a/flac` → audio; everything else → other.

**Download** validates the key (must start with `plans/`, no `..`/separators/control characters) and responds with `Content-Type` (from stored metadata or the extension), `Content-Disposition: attachment; filename="..."`, `Content-Length` and a small `Cache-Control`.

**Upload** (for the GitHub Actions render workflow later): raw body with `?name=final.mp4`, or `multipart/form-data` with a `file` field (its filename is used when `?name=` is omitted). Auth: rejected outright without the R2 binding; if the optional Worker secret `ARTIFACT_UPLOAD_TOKEN` is set, the caller must send header `x-storyforge-token: <token>` (401 otherwise). If the secret is unset the endpoint accepts any caller — **set `ARTIFACT_UPLOAD_TOKEN` before exposing the Worker publicly**. It is not synced by the deploy workflow yet (add `wrangler secret put ARTIFACT_UPLOAD_TOKEN` manually, or add it to the sync list once the repo secret exists).

### Enabling R2 later

1. Create the bucket: `npx wrangler r2 bucket create storyforge-assets`.
2. Add to `cf-worker/wrangler.toml`:

   ```toml
   [[r2_buckets]]
   binding = "ASSETS"
   bucket_name = "storyforge-assets"
   ```

3. `npm run deploy` (or push to `master`). The code auto-detects the binding — no route changes needed; list/download/upload switch on immediately.
4. Optionally set `ARTIFACT_UPLOAD_TOKEN` (`npx wrangler secret put ARTIFACT_UPLOAD_TOKEN`) and reuse the same value as the `x-storyforge-token` header in the render workflow.

## GitHub plan commit

`POST /api/github/commit-plan`

```json
{
  "plan_id": "plan_...",
  "repo": "owner/repo",
  "branch": "master",
  "path": "content/plans/plan_....json",
  "message": "chore(content): add generated plan"
}
```

Requires `GITHUB_TOKEN` with repo contents write permission. Uses GitHub Contents API.

## Plan -> GitHub render -> status callback

The full loop: this Worker plans, GitHub Actions renders, the status comes back to the Worker.

1. **Generate** - `POST /api/generate/plan` runs the prompt engine (`src/prompt-engine.ts`) and stores a `ContentPlan` in KV.
2. **Commit** - `POST /api/github/commit-plan {"plan_id":"plan_..."}` writes the plan verbatim to `content/plans/<plan_id>.json` on the target branch.
3. **Dispatch** - create a job with `POST /api/jobs`, then `POST /api/jobs/<job_id>/render-dispatch` (optional body):
   ```json
   { "plan_path": "content/plans/plan_....json", "worker_url": "https://storyforge-control-plane.<account>.workers.dev" }
   ```
   - `plan_path` resolution: request body -> `job.payload.plan_path` -> `content/plans/<plan_id>.json` (plan id from body or `job.metadata.plan_id`). Unresolvable = input omitted.
   - `worker_url` resolution: request body -> `WORKER_URL` var (`wrangler.toml` `[vars]`). Unresolvable = input omitted.
   - Dispatched inputs: `job_id`, `job_type`, `plan_path`, `worker_url`. On success the job becomes `queued` and KV metadata records `plan_path`, `worker_url`, `dispatch_inputs`, `dispatched_at`; on failure the response is HTTP 502 with `metadata.render_dispatch_error`.
   - Point it at the plan renderer with `"workflow": "render-content-plan.yml"` (otherwise `GITHUB_WORKFLOW` is used).
   - **GitHub rejects inputs a workflow does not declare** (422 `Unexpected inputs provided`). `.github/workflows/render-content-plan.yml` declares all four; any other target workflow must declare them too.
4. **Render** - `.github/workflows/render-content-plan.yml` checks out the repo, installs `ffmpeg` + `libegl1/libgl1/libgles2/libfontconfig1/libglib2.0-0` + `skia-python pillow numpy soundfile opencv-python-headless`, then:
   - `python -m documentary_factory.integration.plan_to_project --plan "$PLAN_PATH" --out build/content_plan_project.json` - maps `scenes[]` (narration, `duration_seconds`, `on_screen_text`, SEO) to a SceneSpec project and validates it with `documentary_factory.core.validate` before writing;
   - `python -m documentary_factory.integration.render_project --project build/content_plan_project.json --output-dir render_output --report render_output/content_plan_report.json` - model-free Skia + ffmpeg render, SRT subtitles, QA gates;
   - uploads artifact **`final-video-<job_id>`** (`content_plan.mp4`, `content_plan.srt`, `content_plan_report.json`).
5. **Status back** - `.github/scripts/report_job_status.sh` POSTs `{"status":"running"}` before rendering and `{"status":"completed"}` / `{"status":"failed"}` afterwards (`if: always()`), including `github.run_id`/`run_url` and `metadata` (`artifact`, `plan_path`, `output_video`, `qa_passed`), to `<worker_url>/api/jobs/<job_id>/status`. The Worker's status endpoint writes the job back to KV (`status`, `started_at`/`finished_at`, `github`, `metadata`).

Callback auth: if the Worker has `API_AUTH_TOKEN` set, add the same value as a GitHub Actions secret named `API_AUTH_TOKEN`, otherwise the callback is answered 401 (tolerated).

Smoke-test without any plan generation (uses the committed fixture `content/plans/sample-plan.json`):

```bash
gh workflow run render-content-plan.yml --ref master \
  -f plan_path=content/plans/sample-plan.json \
  -f job_id=job_local_smoke \
  -f worker_url=https://storyforge-control-plane.asifaliasmr05.workers.dev
```

### Honest limits

- **Same ref**: the plan must be committed on the branch the Worker dispatches (default `master`); otherwise the run fails fast with `Plan file not found`.
- **No callback config = no callback**: if neither `worker_url` nor `WORKER_URL` is set, nothing is posted and the job stays `queued` until a webhook or a manual `POST /api/jobs/:id/status`.
- **Callback is best effort**: 401 (auth token mismatch), 404 (job id not in storage, e.g. the in-memory store restarted) and network errors are logged and tolerated - the workflow result is never changed by them.
- **Model-free render**: no TTS, image or music generation. `narration` is burned in as a caption and written to the SRT; the audio track is silence plus synthetic SFX cues. Voice-over files are not produced.
- **`qa_passed` is measured**, not assumed: it comes from the QA report (duration, resolution, black-frame and contrast gates). A missing report yields an empty value.
- **`workflow_dispatch` needs the workflow file** present on the dispatched ref.
- **Converter needs no third-party packages** (stdlib + `documentary_factory.core`); rendering additionally needs Skia/ffmpeg, which only the CI runner (or a local machine with those installed) has.

## Environment variables / secrets

Non-secret vars (`wrangler.toml` `[vars]` or dashboard):
- `ENVIRONMENT` - environment label
- `CORS_ORIGIN` - CORS origin, default `*`
- `GITHUB_REPO` - default `owner/repo`
- `GITHUB_WORKFLOW` - default workflow file for dispatch
- `WORKER_URL` - public base URL of this Worker; default status-callback target for `render-dispatch`
- `AI_PROVIDER` - `openrouter` | `nvidia` | `workers-ai` | `openai-compatible`
- `AI_MODEL` - default model override
- `OPENROUTER_BASE_URL` - optional override (default `https://openrouter.ai/api/v1`)
- `NVIDIA_BASE_URL` - optional override (default `https://integrate.api.nvidia.com/v1`)
- `AI_BASE_URL` - generic OpenAI-compatible base URL
- `IMAGE_API_BASE_URL` / `AUDIO_API_BASE_URL` - optional external media provider config indicators

Secrets (`wrangler secret put ...`, never commit):
- `GITHUB_TOKEN` - GitHub PAT/fine-grained token for workflow dispatch and repo contents API
- `GITHUB_WEBHOOK_SECRET` - optional HMAC secret for webhook verification
- `API_AUTH_TOKEN` - optional bearer token protecting write endpoints
- `OPENROUTER_API_KEY` - OpenRouter API key
- `NVIDIA_API_KEY` - NVIDIA NIM API key
- `AI_API_KEY` - generic OpenAI-compatible API key
- `IMAGE_API_KEY` - optional external image generation key
- `AUDIO_API_KEY` - optional external audio/TTS generation key
- `ARTIFACT_UPLOAD_TOKEN` - optional; when set, `POST /api/artifacts/:plan_id` requires header `x-storyforge-token` with this value

Optional binding:
- `AI` - Cloudflare Workers AI binding (`[ai] binding = "AI"`) for `AI_PROVIDER=workers-ai`
- `ASSETS` - R2 bucket binding (`[[r2_buckets]] binding = "ASSETS"`) for artifacts; not bound yet (see **Artifacts (R2 storage)** above)

## Local dev

```bash
npm install
npm run check
npm run dev
```

Copy `.dev.vars.example` to `.dev.vars` for local secrets/vars (never commit). Without `JOBS_KV`, jobs/plans are stored in-memory (ephemeral).

## Storage

`JOBS_KV` stores job and plan metadata. Configure KV for persistence; memory fallback is ephemeral and per-isolate.

## GitHub connection

### Worker -> GitHub
- Workflow dispatch: `POST /api/jobs/:id/dispatch` or `/api/jobs/:id/render-dispatch`
- Commit generated plan: `POST /api/github/commit-plan`

### GitHub -> Worker
- Webhook: `POST /api/github/webhook` (set `GITHUB_WEBHOOK_SECRET`)
- Direct callback: `POST /api/jobs/:id/status` with `Authorization: Bearer $API_AUTH_TOKEN`

## Deploy

```bash
npm run deploy
```

CI deploy: `.github/workflows/deploy-cloudflare-worker.yml` uses `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` GitHub secrets, runs `npm run check`, then `wrangler deploy`. It also syncs existing repo secrets to Worker secrets with the `if [ -n ... ]` guard (missing secrets are skipped): `OPENROUTER_API_KEY`, `AI_API_KEY`, and `GH_REPO_TOKEN` → Worker secret `GITHUB_TOKEN` (used for workflow dispatch, plan commits, and the best-effort run cancel in `POST /api/jobs/:id/cancel`).

## Limitations

- **No heavy rendering on Worker**. FFmpeg/Skia/Manim rendering must run on GitHub Actions/self-hosted runners or external render APIs.
- **No fake media generation**. Scene asset endpoint returns prompts and provider TODOs when media API keys are not configured.
- **AI keys required for generation**. `/api/generate/plan` returns a clear configuration error if the selected provider is not configured.
- **In-memory fallback is ephemeral**. Configure `JOBS_KV` for persistent jobs/plans.
- **KV index is simple**. Suitable for small control-plane usage, not high-concurrency production queueing.
- **Auth recommended**. Set `API_AUTH_TOKEN` before exposing write endpoints publicly.
- **No secrets in repo**. Keep `.dev.vars`, tokens, and API keys out of git.
