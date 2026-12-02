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
- `GET /api/jobs` - list jobs
- `GET /api/jobs/:id` - get job
- `POST /api/jobs/:id/retry` - retry failed/cancelled/completed job within retry budget
- `POST /api/jobs/:id/status` - authenticated/manual status update
- `POST /api/jobs/:id/dispatch` - trigger GitHub workflow dispatch for a job
- `POST /api/jobs/:id/render-dispatch` - dispatch GitHub workflow/repo action for heavy render
- `POST /api/generate/plan` - idea -> full content plan JSON (AI provider required)
- `POST /api/generate/scene-assets` - scene prompts -> image/audio/video requests; prompts+TODOs if media APIs missing
- `GET /api/plans` - list generated plans
- `GET /api/plans/:id` - get generated plan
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

Non-secret vars in `wrangler.toml` / dashboard:
- `ENVIRONMENT` - environment label
- `CORS_ORIGIN` - CORS origin, default `*`
- `GITHUB_REPO` - default `owner/repo`, e.g. `asu-dev-ai/storyforge`
- `GITHUB_WORKFLOW` - default workflow file/name for dispatch, e.g. `factory-render.yml`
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

The target workflow should accept `job_id` and `job_type` inputs.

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

## 6) Frontend <-> Worker connection

`frontend/app.js` supports a configurable API base URL:
- Empty base URL = same-origin `/api/*` (useful behind Pages/Worker routing/proxy)
- Explicit base URL = cross-origin Worker URL (CORS enabled by Worker)

Config can be set in UI, saved in localStorage, or passed as `?api=https://...`.

The frontend now includes a "Generate Plan" form that calls `POST /api/generate/plan` and renders plan sections/JSON.

## 7) Limitations / honesty

- **No heavy rendering on Worker**. Skia/Pillow/FFmpeg/Manim/OpenCV rendering is too heavy for Worker runtime; Worker stores job/plan metadata and orchestrates status/dispatch.
- **No fake media generation**. `POST /api/generate/scene-assets` returns prompts and provider TODOs when image/audio API keys are not configured.
- **AI provider secrets required**. `POST /api/generate/plan` requires a configured AI provider (OpenRouter, NVIDIA NIM, Workers AI binding, or generic OpenAI-compatible API key+base URL).
- **In-memory fallback is ephemeral**. Without `JOBS_KV`, jobs/plans are lost on isolate restart/redeploy. Use KV for persistence.
- **KV index is simple**. Job/plan listing uses simple index keys; suitable for small control-plane usage, not high-concurrency production queueing.
- **GitHub dispatch is control-plane only**. Dispatch triggers a workflow; you still need a workflow/runner that performs rendering and reports status back.
- **Webhook matching is best-effort**. Include `job_id` in workflow/job naming or payload for reliable correlation.
- **Auth is optional but recommended**. Set `API_AUTH_TOKEN` before exposing write endpoints publicly.
- **No secrets in repo**. Keep `cf api.txt`, `.dev.vars`, tokens, and API keys out of git.
