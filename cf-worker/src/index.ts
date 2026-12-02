import { Hono } from "hono";
import { cors } from "hono/cors";
import templates from "./data/templates.json";
import { dispatchGitHubWorkflow, extractJobIdFromWebhook, mapWorkflowStatus, verifyGitHubSignature } from "./github";
import { getStore, storageWarning } from "./store";
import type { Env, JobRecord, JobStatus } from "./types";

type AppEnv = { Bindings: Env };

const app = new Hono<AppEnv>();

app.use("*", async (c, next) => {
  const origin = c.env.CORS_ORIGIN || "*";
  const mw = cors({
    origin,
    allowMethods: ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allowHeaders: ["Content-Type", "Authorization", "X-GitHub-Event", "X-Hub-Signature-256"],
    maxAge: 86400,
  });
  return mw(c, next);
});

function requireAuth(c: any): Response | null {
  const token = c.env.API_AUTH_TOKEN;
  if (!token) return null;
  const header = c.req.header("authorization") || "";
  const provided = header.startsWith("Bearer ") ? header.slice(7) : "";
  if (provided !== token) {
    return c.json({ error: "Unauthorized" }, 401);
  }
  return null;
}

function jsonError(c: any, status: number, message: string, extra?: Record<string, unknown>) {
  return c.json({ error: message, ...extra }, status);
}

function sanitizeJob(job: JobRecord) {
  return job;
}

function canRetry(job: JobRecord): boolean {
  return job.status === "failed" || job.status === "cancelled" || job.status === "completed";
}

app.get("/", (c) => {
  return c.json({
    name: "storyforge-control-plane",
    ok: true,
    message: "Cloudflare Worker control plane for Storyforge. See /api/health and /api/templates.",
  });
});

app.get("/api/health", (c) => {
  const { mode } = getStore(c.env);
  return c.json({
    ok: true,
    service: "storyforge-control-plane",
    environment: c.env.ENVIRONMENT || "development",
    storage: mode,
    warning: storageWarning(mode),
    github: {
      repo: c.env.GITHUB_REPO || null,
      workflow: c.env.GITHUB_WORKFLOW || null,
      token_configured: Boolean(c.env.GITHUB_TOKEN),
      webhook_secret_configured: Boolean(c.env.GITHUB_WEBHOOK_SECRET),
    },
    notes: [
      "Heavy rendering (Skia/ffmpeg/Manim) does NOT run on Cloudflare Workers. This Worker is a control plane/API/job metadata service.",
      "Use GitHub Actions/self-hosted runners or external render workers for actual rendering.",
    ],
    timestamp: new Date().toISOString(),
  });
});

app.get("/api/templates", (c) => {
  return c.json({
    items: templates,
    count: Array.isArray(templates) ? templates.length : 0,
  });
});

app.get("/api/jobs", async (c) => {
  const { store } = getStore(c.env);
  const jobs = await store.list();
  return c.json({ items: jobs.map(sanitizeJob), count: jobs.length });
});

app.post("/api/jobs", async (c) => {
  const auth = requireAuth(c);
  if (auth) return auth;
  const { store } = getStore(c.env);
  let body: any = {};
  try {
    body = await c.req.json();
  } catch {
    return jsonError(c, 400, "Invalid JSON body");
  }

  const type = typeof body.type === "string" && body.type.trim() ? body.type.trim() : "render";
  const payload = body.payload && typeof body.payload === "object" ? body.payload : body.project ? { project: body.project } : {};
  const maxRetries = Number.isFinite(body.max_retries) ? Math.max(0, Number(body.max_retries)) : 2;
  const requestedStatus = normalizeIncomingStatus(body.status);
  const github = body.github && typeof body.github === "object" ? body.github : {};

  const job = await store.create({
    type,
    payload,
    status: requestedStatus || "queued",
    max_retries: maxRetries,
    attempts: 0,
    error: null,
    github: {
      repo: typeof github.repo === "string" ? github.repo : c.env.GITHUB_REPO,
      workflow: typeof github.workflow === "string" ? github.workflow : c.env.GITHUB_WORKFLOW,
      ref: typeof github.ref === "string" ? github.ref : "master",
    },
    metadata: body.metadata && typeof body.metadata === "object" ? body.metadata : undefined,
  });

  const shouldDispatch = body.dispatch === true || github.dispatch === true;
  if (shouldDispatch) {
    const dispatch = await dispatchGitHubWorkflow(c.env, job, {
      repo: typeof github.repo === "string" ? github.repo : undefined,
      workflow: typeof github.workflow === "string" ? github.workflow : undefined,
      ref: typeof github.ref === "string" ? github.ref : undefined,
    });
    job.github = { ...job.github, dispatch_response: dispatch.body };
    if (dispatch.ok) {
      job.status = "queued";
      job.metadata = { ...(job.metadata || {}), dispatch_status: dispatch.status };
    } else {
      job.metadata = { ...(job.metadata || {}), dispatch_error: dispatch.body, dispatch_status: dispatch.status };
    }
    await store.save(job);
  }

  return c.json({ job: sanitizeJob(job) }, 201);
});

app.get("/api/jobs/:id", async (c) => {
  const { store } = getStore(c.env);
  const job = await store.get(c.req.param("id"));
  if (!job) return jsonError(c, 404, "Job not found");
  return c.json({ job: sanitizeJob(job) });
});

app.post("/api/jobs/:id/retry", async (c) => {
  const auth = requireAuth(c);
  if (auth) return auth;
  const { store } = getStore(c.env);
  const job = await store.get(c.req.param("id"));
  if (!job) return jsonError(c, 404, "Job not found");
  if (!canRetry(job)) {
    return jsonError(c, 409, `Job in status '${job.status}' cannot be retried`, { job: sanitizeJob(job) });
  }
  if (job.attempts >= job.max_retries) {
    return jsonError(c, 409, "Job exceeded max_retries; increase max_retries or create a new job", { job: sanitizeJob(job) });
  }
  job.attempts += 1;
  job.status = "queued";
  job.error = null;
  job.finished_at = undefined;
  job.started_at = undefined;
  job.updated_at = new Date().toISOString();
  const saved = await store.save(job);
  return c.json({ job: sanitizeJob(saved), retried: true });
});

app.post("/api/jobs/:id/status", async (c) => {
  const auth = requireAuth(c);
  if (auth) return auth;
  const { store } = getStore(c.env);
  const job = await store.get(c.req.param("id"));
  if (!job) return jsonError(c, 404, "Job not found");
  let body: any = {};
  try { body = await c.req.json(); } catch { return jsonError(c, 400, "Invalid JSON body"); }
  const status = normalizeIncomingStatus(body.status);
  if (!status) return jsonError(c, 400, "Invalid status; use queued|running|completed|failed|cancelled");
  job.status = status;
  if (typeof body.error === "string") job.error = body.error;
  if (status === "running" && !job.started_at) job.started_at = new Date().toISOString();
  if (status === "completed" || status === "failed" || status === "cancelled") job.finished_at = new Date().toISOString();
  if (status === "completed") job.error = null;
  if (body.github && typeof body.github === "object") job.github = { ...(job.github || {}), ...body.github };
  if (body.metadata && typeof body.metadata === "object") job.metadata = { ...(job.metadata || {}), ...body.metadata };
  const saved = await store.save(job);
  return c.json({ job: sanitizeJob(saved) });
});

app.post("/api/jobs/:id/dispatch", async (c) => {
  const auth = requireAuth(c);
  if (auth) return auth;
  const { store } = getStore(c.env);
  const job = await store.get(c.req.param("id"));
  if (!job) return jsonError(c, 404, "Job not found");
  let body: any = {};
  try { body = await c.req.json(); } catch { body = {}; }
  const dispatch = await dispatchGitHubWorkflow(c.env, job, {
    repo: typeof body.repo === "string" ? body.repo : undefined,
    workflow: typeof body.workflow === "string" ? body.workflow : undefined,
    ref: typeof body.ref === "string" ? body.ref : undefined,
  });
  job.github = {
    ...(job.github || {}),
    repo: typeof body.repo === "string" ? body.repo : job.github?.repo || c.env.GITHUB_REPO,
    workflow: typeof body.workflow === "string" ? body.workflow : job.github?.workflow || c.env.GITHUB_WORKFLOW,
    ref: typeof body.ref === "string" ? body.ref : job.github?.ref || "master",
    dispatch_response: dispatch.body,
  };
  job.metadata = { ...(job.metadata || {}), last_dispatch_status: dispatch.status, last_dispatch_ok: dispatch.ok };
  if (dispatch.ok && job.status === "failed") {
    job.status = "queued";
    job.error = null;
  }
  const saved = await store.save(job);
  return c.json({ ok: dispatch.ok, dispatch_status: dispatch.status, dispatch: dispatch.body, job: sanitizeJob(saved) }, dispatch.ok ? 200 : 502);
});

app.post("/api/github/webhook", async (c) => {
  const rawBody = await c.req.text();
  if (c.env.GITHUB_WEBHOOK_SECRET) {
    const sig = c.req.header("x-hub-signature-256") || null;
    const ok = await verifyGitHubSignature(rawBody, sig, c.env.GITHUB_WEBHOOK_SECRET);
    if (!ok) return jsonError(c, 401, "Invalid webhook signature");
  }

  let payload: any = {};
  try { payload = rawBody ? JSON.parse(rawBody) : {}; } catch { return jsonError(c, 400, "Invalid JSON webhook payload"); }

  const event = c.req.header("x-github-event") || "unknown";
  const { store } = getStore(c.env);
  const jobId = c.req.query("job_id") || extractJobIdFromWebhook(payload);
  let job: JobRecord | null = null;

  if (jobId) job = await store.get(jobId);
  if (!job && payload?.workflow_run?.id) {
    const jobs = await store.list();
    job = jobs.find((j) => j.github?.run_id === payload.workflow_run.id) || null;
  }

  if (!job) {
    return c.json({ ok: true, ignored: true, reason: "No matching job found", event });
  }

  const mapped = event === "workflow_run" ? mapWorkflowStatus(payload.action, payload.workflow_run) : null;
  if (mapped) {
    job.status = mapped.status;
    if (mapped.error !== undefined) job.error = mapped.error;
    if (mapped.status === "running" && !job.started_at) job.started_at = new Date().toISOString();
    if (["completed", "failed", "cancelled"].includes(mapped.status)) job.finished_at = new Date().toISOString();
  }

  // Allow explicit status override in client_payload/payload for custom workflows
  const explicitStatus = normalizeIncomingStatus(payload?.status || payload?.client_payload?.status);
  if (explicitStatus) {
    job.status = explicitStatus;
    if (typeof (payload?.error || payload?.client_payload?.error) === "string") {
      job.error = payload.error || payload.client_payload.error;
    }
    if (explicitStatus === "completed") job.error = null;
    if (["completed", "failed", "cancelled"].includes(explicitStatus)) job.finished_at = new Date().toISOString();
  }

  job.github = {
    ...(job.github || {}),
    last_webhook_event: event,
    last_webhook_at: new Date().toISOString(),
    run_id: payload?.workflow_run?.id ?? job.github?.run_id,
    run_url: payload?.workflow_run?.html_url ?? job.github?.run_url,
  };
  const saved = await store.save(job);
  return c.json({ ok: true, event, job: sanitizeJob(saved) });
});

app.notFound((c) => jsonError(c, 404, "Not found", { path: c.req.path }));
app.onError((err, c) => {
  console.error(err);
  return jsonError(c, 500, "Internal error", { message: err instanceof Error ? err.message : String(err) });
});

function normalizeIncomingStatus(value: unknown): JobStatus | null {
  if (typeof value !== "string") return null;
  const s = value.toLowerCase().trim();
  if (s === "queued" || s === "running" || s === "completed" || s === "failed" || s === "cancelled") return s;
  return null;
}

export default app;
