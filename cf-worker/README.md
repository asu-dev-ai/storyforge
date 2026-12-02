# Storyforge Cloudflare Worker Control Plane

This Worker is a **control-plane API** for Storyforge. It stores job metadata, serves template summaries, and connects to GitHub for workflow dispatch/webhook status updates.

> **Important:** Heavy rendering (Skia/Pillow/FFmpeg/Manim/OpenCV) does **not** run on Cloudflare Workers. Use the existing Python pipeline and GitHub Actions/self-hosted runners for actual rendering.

## Endpoints

| Method | Path | Auth | Purpose |
|---|---|---:|---|
| GET | `/api/health` | no | Health, storage mode, config, limitations |
| GET | `/api/templates` | no | Embedded template summaries |
| POST | `/api/jobs` | optional | Create job (`type`, `payload`, `max_retries`, optional `github`, `dispatch`) |
| GET | `/api/jobs` | no | List jobs |
| GET | `/api/jobs/:id` | no | Get job details |
| POST | `/api/jobs/:id/retry` | optional | Retry failed/cancelled/completed job |
| POST | `/api/jobs/:id/status` | optional | Manual/status callback update |
| POST | `/api/jobs/:id/dispatch` | optional | Trigger GitHub `workflow_dispatch` for job |
| POST | `/api/github/webhook` | signature | Receive GitHub webhook; optional HMAC verification |

Auth: if `API_AUTH_TOKEN` is set, write endpoints require `Authorization: Bearer <token>`.

## Local dev

```bash
npm install
npm run check
npm run dev
```

Without `JOBS_KV`, jobs are stored in-memory (ephemeral). Configure KV for persistence.

## Storage bindings

`wrangler.toml` includes commented `JOBS_KV` binding. Create and bind a KV namespace for persistent job metadata.

## GitHub connection

### Trigger workflow dispatch (Worker -> GitHub)

Set Worker secrets/vars:
- `GITHUB_TOKEN` (secret) - token with Actions workflow dispatch permission
- `GITHUB_REPO` (var) - `owner/repo`
- `GITHUB_WORKFLOW` (var) - workflow file, e.g. `factory-render.yml`

Call `POST /api/jobs/:id/dispatch` or create job with `"dispatch": true`.

### Receive status updates (GitHub -> Worker)

Option 1: GitHub webhook to `/api/github/webhook`. Set `GITHUB_WEBHOOK_SECRET` and configure same secret in GitHub webhook. Send `Workflow runs` events. Include `job_id` in workflow inputs/name/payload for correlation.

Option 2: GitHub Action callback to `/api/jobs/:id/status` with `Authorization: Bearer $API_AUTH_TOKEN`.

## Deploy

```bash
npm run deploy
```

CI deploy: `.github/workflows/deploy-cloudflare-worker.yml` uses `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` GitHub secrets.
