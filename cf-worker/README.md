# Storyforge Cloudflare Worker Control Plane

This Worker is a **control-plane API** for Storyforge. It stores job and content-plan metadata, serves template summaries, generates prompt-engineered video content plans via configurable AI providers, and connects to GitHub for workflow dispatch/webhook status updates and plan commits.

> **Important:** Heavy rendering (Skia/Pillow/FFmpeg/Manim/OpenCV) does **not** run on Cloudflare Workers. Use the existing Python pipeline and GitHub Actions/self-hosted runners or external render APIs for actual rendering. Scene asset generation returns prompts/provider TODOs unless external media APIs are configured; no fake media generation is performed.

## Endpoints

| Method | Path | Auth | Purpose |
|---|---|---:|---|
| GET | `/api/health` | no | Health, storage mode, GitHub/AI config, limitations |
| GET | `/api/templates` | no | Embedded template summaries |
| POST | `/api/jobs` | optional | Create job (`type`, `payload`, `max_retries`, optional `github`, `dispatch`) |
| GET | `/api/jobs` | no | List jobs |
| GET | `/api/jobs/:id` | no | Get job details |
| POST | `/api/jobs/:id/retry` | optional | Retry failed/cancelled/completed job |
| POST | `/api/jobs/:id/status` | optional | Manual/status callback update |
| POST | `/api/jobs/:id/dispatch` | optional | Trigger GitHub `workflow_dispatch` for job |
| POST | `/api/jobs/:id/render-dispatch` | optional | Dispatch GitHub workflow/repo action for heavy render |
| POST | `/api/generate/plan` | optional | Generate full video content plan from idea (AI provider) |
| POST | `/api/generate/scene-assets` | optional | Build scene image/audio/video requests; prompts+TODOs if media APIs missing |
| GET | `/api/plans` | no | List generated plans |
| GET | `/api/plans/:id` | no | Get generated plan |
| POST | `/api/github/commit-plan` | optional | Commit generated plan JSON to GitHub repo path |
| GET | `/api/github/status` | no | Safe GitHub config/capability status (no secrets) |
| POST | `/api/github/webhook` | signature | Receive GitHub webhook; optional HMAC verification |

Auth: if `API_AUTH_TOKEN` is set, write endpoints require `Authorization: Bearer <token>`.

## Generate Plan request

`POST /api/generate/plan`

```json
{
  "idea": "How coral reefs recover after bleaching",
  "audience": "curious general audience",
  "duration": "60 seconds",
  "platform": "YouTube Shorts",
  "tone": "cinematic, hopeful",
  "language": "English",
  "provider": "openrouter",
  "model": "openai/gpt-4o-mini"
}
```

Returns a stored plan with: idea summary/angle, hook, title options, thumbnail prompt, full script, scene-by-scene breakdown (id, duration, narration, visual/image prompt, motion/camera, SFX/music cue, on-screen text), SEO package (title, description, tags, hashtags, chapters), voiceover script, captions, and generation metadata.

## Scene asset requests

`POST /api/generate/scene-assets`

```json
{ "plan_id": "plan_...", "scene_ids": ["scene_01"] }
```

If `IMAGE_API_KEY`/`AUDIO_API_KEY` (or base URLs) are not configured, response includes `prompt_only` requests and provider TODOs. No fake media is generated.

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

## Environment variables / secrets

Non-secret vars (`wrangler.toml` `[vars]` or dashboard):
- `ENVIRONMENT` - environment label
- `CORS_ORIGIN` - CORS origin, default `*`
- `GITHUB_REPO` - default `owner/repo`
- `GITHUB_WORKFLOW` - default workflow file for dispatch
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

Optional binding:
- `AI` - Cloudflare Workers AI binding (`[ai] binding = "AI"`) for `AI_PROVIDER=workers-ai`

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

CI deploy: `.github/workflows/deploy-cloudflare-worker.yml` uses `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` GitHub secrets.

## Limitations

- **No heavy rendering on Worker**. FFmpeg/Skia/Manim rendering must run on GitHub Actions/self-hosted runners or external render APIs.
- **No fake media generation**. Scene asset endpoint returns prompts and provider TODOs when media API keys are not configured.
- **AI keys required for generation**. `/api/generate/plan` returns a clear configuration error if the selected provider is not configured.
- **In-memory fallback is ephemeral**. Configure `JOBS_KV` for persistent jobs/plans.
- **KV index is simple**. Suitable for small control-plane usage, not high-concurrency production queueing.
- **Auth recommended**. Set `API_AUTH_TOKEN` before exposing write endpoints publicly.
- **No secrets in repo**. Keep `.dev.vars`, tokens, and API keys out of git.
