import { Hono } from "hono";
import { cors } from "hono/cors";
import templates from "./data/templates.json";
import { generateJSON, getProviderStatus, normalizeProviderName } from "./ai";
import {
  commitGitHubFile,
  dispatchGitHubWorkflow,
  extractJobIdFromWebhook,
  getGitHubRepoStatus,
  mapWorkflowStatus,
  verifyGitHubSignature,
} from "./github";
import { buildSceneAssetPrompt, seoLimitsFor, type PlanInput, type PromptMessage } from "./prompt-engine";
import { runDirector, type DirectorCall } from "./director";
import { getPlanStore } from "./plan-store";
import {
  ARTIFACT_KEY_PREFIX,
  baseName,
  contentTypeFor,
  getArtifact,
  isSafeKey,
  isSafeSegment,
  isStorageConfigured,
  listArtifacts,
  putArtifact,
} from "./artifacts";
import { getStore, storageWarning } from "./store";
import { VOICEOVER_PROVIDERS, normalizeVoiceover, voiceoverProvidersSummary } from "./voiceover";
import type { AspectRatio, ContentPlan, Env, JobRecord, JobStatus, ScenePlan, SeoPackage, StyleMode } from "./types";

type AppEnv = { Bindings: Env };

const app = new Hono<AppEnv>();

app.use("*", async (c, next) => {
  const origin = c.env.CORS_ORIGIN || "*";
  const mw = cors({
    origin,
    allowMethods: ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allowHeaders: ["Content-Type", "Authorization", "X-GitHub-Event", "X-Hub-Signature-256", "X-Storyforge-Token"],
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

function asString(v: unknown, fallback = ""): string {
  return typeof v === "string" && v.trim() ? v.trim() : fallback;
}
function asStringArray(v: unknown, fallback: string[] = []): string[] {
  if (!Array.isArray(v)) return fallback;
  const items = v.map((x) => (typeof x === "string" ? x.trim() : "")).filter(Boolean);
  return items.length ? items : fallback;
}
function asNumber(v: unknown, fallback: number): number {
  const n = typeof v === "number" ? v : typeof v === "string" ? Number(v) : NaN;
  return Number.isFinite(n) && n > 0 ? n : fallback;
}

/**
 * Resolve the repo path of the content plan a render job should consume.
 * Order: request body -> job payload -> plan id -> content/plans/<plan_id>.json.
 * Returns "" when it cannot be resolved; callers must then omit the input.
 */
function resolveRenderPlanPath(body: any, job: JobRecord): string {
  const direct = asString(body?.plan_path ?? body?.planPath);
  if (direct) return direct;
  const payload = job.payload && typeof job.payload === "object" ? (job.payload as Record<string, unknown>) : {};
  const fromPayload = asString(payload.plan_path);
  if (fromPayload) return fromPayload;
  const planId =
    asString(body?.plan_id ?? body?.planId) ||
    asString(payload.plan_id) ||
    asString(job.metadata?.plan_id);
  return planId ? `content/plans/${planId}.json` : "";
}

const KNOWN_CATEGORIES = new Set(["history", "technology", "business_finance", "science", "biography"]);
const KNOWN_PLATFORMS = new Set(["youtube", "instagram", "tiktok"]);

/** Clamp duration_seconds into 30..1200; non-numeric falls back to 60. */
function normalizeDurationSeconds(v: unknown): number {
  const n = typeof v === "number" ? v : typeof v === "string" && v.trim() ? Number(v) : NaN;
  if (!Number.isFinite(n)) return 60;
  return Math.min(1200, Math.max(30, Math.round(n)));
}

/** Normalize aspect ratio to "16:9" | "9:16"; anything else -> "16:9". */
function normalizeAspectRatio(v: unknown): AspectRatio {
  const s = typeof v === "string" ? v.trim().toLowerCase().replace(/\s+/g, "") : "";
  if (s === "9:16" || s === "9x16" || s === "portrait" || s === "vertical") return "9:16";
  return "16:9";
}

/** Normalize style mode to "reference" | "dynamic"; default "dynamic". */
function normalizeStyleMode(v: unknown): StyleMode {
  return typeof v === "string" && v.trim().toLowerCase() === "reference" ? "reference" : "dynamic";
}

/** Normalize platform to youtube|instagram|tiktok (free text falls back to youtube). */
function normalizePlatform(v: unknown): string {
  const s = typeof v === "string" ? v.trim().toLowerCase() : "";
  if (KNOWN_PLATFORMS.has(s)) return s;
  if (s.includes("tiktok")) return "tiktok";
  if (s.includes("instagram") || s.includes("reels")) return "instagram";
  if (s.includes("youtube") || s.includes("shorts")) return "youtube";
  return s || "youtube";
}

/** Category: known slugs pass through lowercased; free text is kept trimmed. */
function normalizeCategory(v: unknown): string {
  const s = typeof v === "string" ? v.trim() : "";
  if (!s) return "";
  const lower = s.toLowerCase().replace(/[\s-]+/g, "_");
  if (KNOWN_CATEGORIES.has(lower)) return lower;
  return s;
}

function normalizePlanInput(body: any): PlanInput & { provider?: string; model?: string } {
  const style_mode = normalizeStyleMode(body?.style_mode);
  const reference_notes = asString(body?.reference_notes);
  return {
    idea: asString(body?.idea),
    audience: asString(body?.audience),
    duration: asString(body?.duration),
    duration_seconds: normalizeDurationSeconds(body?.duration_seconds),
    category: normalizeCategory(body?.category),
    template_variant: asString(body?.template_variant || body?.templateVariant),
    style_mode,
    reference_notes,
    aspect_ratio: normalizeAspectRatio(body?.aspect_ratio || body?.aspectRatio),
    voiceover: normalizeVoiceover(body?.voiceover),
    platform: normalizePlatform(body?.platform),
    tone: asString(body?.tone),
    language: asString(body?.language),
    seo_language: asString(body?.seo_language || body?.seoLanguage),
    goal: asString(body?.goal),
    brand: asString(body?.brand),
    callToAction: asString(body?.callToAction || body?.call_to_action),
    extraInstructions: asString(body?.extraInstructions || body?.extra_instructions),
    provider: asString(body?.provider),
    model: asString(body?.model),
  };
}

function coerceScenes(raw: unknown, durationHint: string, aspectRatio: AspectRatio = "16:9"): ScenePlan[] {
  const arr = Array.isArray(raw) ? raw : [];
  const scenes = arr.map((item, i) => {
    const s = item && typeof item === "object" ? (item as Record<string, unknown>) : {};
    const index = Math.max(1, Math.floor(asNumber(s.index, i + 1)));
    const id = asString(s.id, `scene_${String(index).padStart(2, "0")}`);
    return {
      id,
      index,
      title: asString(s.title, `Scene ${index}`),
      duration_seconds: asNumber(s.duration_seconds ?? s.durationSeconds ?? s.duration, 8),
      narration: asString(s.narration, ""),
      visual_prompt: asString(s.visual_prompt ?? s.visualPrompt, ""),
      image_prompt: asString(s.image_prompt ?? s.imagePrompt, asString(s.visual_prompt ?? s.visualPrompt, "")),
      motion_camera: asString(s.motion_camera ?? s.motionCamera ?? s.camera, "slow push-in"),
      sfx_music_cue: asString(s.sfx_music_cue ?? s.sfxMusicCue ?? s.music_cue, "subtle ambient bed"),
      on_screen_text: asString(s.on_screen_text ?? s.onScreenText, ""),
      voiceover_notes: asString(s.voiceover_notes ?? s.voiceoverNotes, "") || undefined,
    } satisfies ScenePlan;
  });
  if (scenes.length) return scenes;
  return [{
    id: "scene_01", index: 1, title: "Opening Hook", duration_seconds: 8,
    narration: "Introduce the core idea with a strong hook.", visual_prompt: `Cinematic opening visual related to the idea, ${aspectRatio} framing.`,
    image_prompt: `Cinematic opening visual related to the idea, high detail, ${aspectRatio}`, motion_camera: "slow push-in",
    sfx_music_cue: "light tension build", on_screen_text: "Hook", voiceover_notes: "Energetic delivery"
  }];
}

function coerceSeo(raw: unknown, input: PlanInput, scenes: ScenePlan[]): SeoPackage {
  const s = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
  const limits = seoLimitsFor(input.platform);
  const chaptersRaw = Array.isArray(s.chapters) ? s.chapters : [];
  const chapters = chaptersRaw.map((c, i) => {
    const ch = c && typeof c === "object" ? (c as Record<string, unknown>) : {};
    const mm = Math.floor((scenes[i]?.duration_seconds ?? 0) / 60);
    const ss = Math.floor((scenes[i]?.duration_seconds ?? 0) % 60);
    // simple cumulative time fallback
    let total = 0;
    for (let j = 0; j < i; j++) total += scenes[j]?.duration_seconds || 0;
    const tmm = Math.floor(total / 60);
    const tss = Math.floor(total % 60);
    return {
      time: asString(ch.time, `${String(tmm).padStart(2, "0")}:${String(tss).padStart(2, "0")}`),
      title: asString(ch.title, scenes[i]?.title || `Chapter ${i + 1}`),
    };
  });
  const fallbackChapters = scenes.length ? scenes.map((sc, i) => {
    let total = 0; for (let j = 0; j < i; j++) total += scenes[j].duration_seconds;
    const mm = Math.floor(total / 60); const ss = Math.floor(total % 60);
    return { time: `${String(mm).padStart(2, "0")}:${String(ss).padStart(2, "0")}`, title: sc.title };
  }) : [{ time: "00:00", title: "Intro" }];
  const hashtags = asStringArray(s.hashtags, []).slice(0, limits.hashtag_max);
  return {
    title: asString(s.title, asString(input.idea).slice(0, limits.title_max) || "Video Title").slice(0, limits.title_max),
    description: asString(s.description, asString(input.idea)).slice(0, limits.description_max),
    tags: asStringArray(s.tags, []),
    hashtags,
    // Instagram/TikTok have no chapter markers — return [] instead of fake timestamps.
    chapters: !limits.chapters ? [] : chapters.length ? chapters : fallbackChapters,
  };
}

function coercePlan(raw: unknown, input: PlanInput): ContentPlan["plan"] {
  const p = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
  const aspectRatio: AspectRatio = input.aspect_ratio || normalizeAspectRatio(p.aspect_ratio);
  const scenes = coerceScenes(p.scenes, input.duration || "", aspectRatio);
  const seo = coerceSeo(p.seo, input, scenes);
  const titleOptions = asStringArray(p.title_options ?? p.titleOptions, [seo.title].filter(Boolean));
  // Config echoes come from the normalized request input (authoritative), not model output.
  const styleMode: StyleMode = input.style_mode || normalizeStyleMode(p.style_mode);
  const voiceover = input.voiceover || normalizeVoiceover(p.voiceover);
  return {
    idea_summary: asString(p.idea_summary ?? p.ideaSummary, input.idea),
    angle: asString(p.angle, ""),
    target_audience: asString(p.target_audience ?? p.targetAudience, input.audience || "general audience"),
    hook: asString(p.hook, ""),
    title_options: titleOptions.length ? titleOptions : [seo.title],
    thumbnail_prompt: asString(p.thumbnail_prompt ?? p.thumbnailPrompt, ""),
    script: asString(p.script, ""),
    duration_seconds: normalizeDurationSeconds(input.duration_seconds ?? p.duration_seconds),
    category: input.category || asString(p.category),
    style_mode: styleMode,
    aspect_ratio: aspectRatio,
    voiceover,
    scenes,
    seo,
    voiceover_script: asString(p.voiceover_script ?? p.voiceoverScript, asString(p.script, "")),
    music_sfx_notes: asString(p.music_sfx_notes ?? p.musicSfxNotes, ""),
    captions: asStringArray(p.captions, []),
    generation_meta: p.generation_meta && typeof p.generation_meta === "object" ? p.generation_meta as Record<string, unknown> : { provider_agnostic: true },
  };
}

function buildSceneAssetRequests(plan: ContentPlan, sceneIds?: string[]) {
  const scenes = (plan.plan.scenes || []).filter((s) => !sceneIds?.length || sceneIds.includes(s.id) || sceneIds.includes(String(s.index)));
  const aspectRatio: AspectRatio =
    plan.plan.aspect_ratio ||
    plan.input.aspect_ratio ||
    // legacy plans (pre-aspect_ratio): preserve the old shorts->vertical heuristic
    (plan.input.platform && plan.input.platform.toLowerCase().includes("short") ? "9:16" : "16:9");
  const voiceover = plan.plan.voiceover || plan.input.voiceover;
  return scenes.map((scene) => {
    const imageConfigured = Boolean(false); // external media generation not wired by default
    const audioConfigured = Boolean(false);
    return {
      scene_id: scene.id,
      index: scene.index,
      title: scene.title,
      duration_seconds: scene.duration_seconds,
      image_request: {
        prompt: scene.image_prompt || scene.visual_prompt,
        negative_prompt: "blurry, watermark, low quality, distorted text, extra limbs",
        aspect_ratio: aspectRatio,
        style_notes: "cinematic, high clarity, suitable for video storyboard/frame generation",
        status: imageConfigured ? "ready_for_external_provider" : "prompt_only",
      },
      audio_request: {
        voiceover_text: scene.narration,
        voice_style: voiceover
          ? `${voiceover.language}/${voiceover.voice || "default"} via ${voiceover.provider || "provider"}${voiceover.status === "coming_soon" ? " (status: coming_soon — not yet synthesizable)" : ""}`
          : "clear, natural, platform-appropriate",
        music_cue: scene.sfx_music_cue,
        sfx_cue: scene.sfx_music_cue,
        status: audioConfigured ? "ready_for_external_provider" : "prompt_only",
      },
      video_request: {
        motion_prompt: scene.motion_camera,
        duration_seconds: scene.duration_seconds,
        camera: scene.motion_camera,
      },
      provider_todos: [
        ...(imageConfigured ? [] : ["Configure IMAGE_API_KEY/IMAGE_API_BASE_URL or connect an external image provider to generate scene images."]),
        ...(audioConfigured ? [] : ["Configure AUDIO_API_KEY/AUDIO_API_BASE_URL or connect an external TTS/music provider to generate narration/SFX."]),
        "Use a GitHub Actions/self-hosted ffmpeg pipeline or external render API to assemble final video; Workers cannot render heavy video.",
      ],
    };
  });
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
  const { mode: planMode } = getPlanStore(c.env);
  return c.json({
    ok: true,
    service: "storyforge-control-plane",
    environment: c.env.ENVIRONMENT || "development",
    storage: mode,
    plan_storage: planMode,
    warning: storageWarning(mode),
    github: getGitHubRepoStatus(c.env),
    ai: {
      default_provider: normalizeProviderName(c.env.AI_PROVIDER, c.env),
      providers: getProviderStatus(c.env),
    },
    voiceover: voiceoverProvidersSummary(),
    notes: [
      "Heavy rendering (Skia/ffmpeg/Manim) does NOT run on Cloudflare Workers. This Worker is a control plane/API/job metadata service.",
      "Use GitHub Actions/self-hosted runners or external render APIs for actual rendering.",
      "AI generation requires provider secrets/bindings (OpenRouter/NVIDIA/Workers AI/OpenAI-compatible).",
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

/** Recent/used template history. No persistent history yet -> empty list (never 404). */
app.get("/api/templates/history", (c) => {
  return c.json({ items: [], count: 0 });
});

/** Single template detail by id. 404 only if no such template. */
app.get("/api/templates/:id", (c) => {
  const id = c.req.param("id");
  const list = Array.isArray(templates) ? (templates as Array<{ id?: string }>) : [];
  const found = list.find((t) => t && t.id === id);
  if (!found) return jsonError(c, 404, "Template not found", { id });
  return c.json(found);
});

app.get("/api/voiceover/providers", (c) => {
  // Static public config list — no secrets, no runtime calls.
  // Response body IS the array, per API contract.
  return c.json(VOICEOVER_PROVIDERS);
});

/**
 * List jobs newest-first. `limit` query: default 20, max 100.
 * Degrades to an empty list (never 5xx) if the KV job index is missing or
 * corrupt — the frontend then shows its friendly empty state.
 */
app.get("/api/jobs", async (c) => {
  try {
    const { store } = getStore(c.env);
    const raw = Number(c.req.query("limit"));
    const limit = Number.isFinite(raw) && raw >= 1 ? Math.min(100, Math.floor(raw)) : 20;
    const jobs = await store.list();
    const items = jobs.slice(0, limit).map(sanitizeJob);
    return c.json({ items, count: items.length });
  } catch (err) {
    console.error("GET /api/jobs list failed, degrading to empty items", err);
    return c.json({ items: [], count: 0 });
  }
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

/**
 * Best-effort cancellation of the GitHub Actions run behind a job
 * (`POST /repos/:owner/:repo/actions/runs/:run_id/cancel`).
 * Never throws; returns an error descriptor when the call fails so the caller
 * can record it in job metadata instead of failing the endpoint.
 */
async function cancelGitHubRun(
  env: Env,
  job: JobRecord,
): Promise<{ attempted: boolean; ok?: boolean; status?: number; error?: unknown }> {
  const runId = job.github?.run_id ?? (job.metadata?.github as { run_id?: number } | undefined)?.run_id;
  const token = env.GITHUB_TOKEN;
  const repo = job.github?.repo || env.GITHUB_REPO;
  if (!runId || !token || !repo) return { attempted: false };
  try {
    const res = await fetch(
      `https://api.github.com/repos/${repo}/actions/runs/${encodeURIComponent(String(runId))}/cancel`,
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "application/vnd.github+json",
          "Content-Type": "application/json",
          "User-Agent": "storyforge-cf-worker",
          "X-GitHub-Api-Version": "2022-11-28",
        },
      },
    );
    if (res.ok) return { attempted: true, ok: true, status: res.status };
    const text = await res.text().catch(() => "");
    let body: unknown = text;
    try {
      body = text ? JSON.parse(text) : null;
    } catch {
      // keep raw text
    }
    return { attempted: true, ok: false, status: res.status, error: body };
  } catch (err) {
    return { attempted: true, ok: false, error: err instanceof Error ? err.message : String(err) };
  }
}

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

/**
 * Cancel a queued/running job. Sets status `cancelled` (+ `cancelled_at`,
 * `updated_at`) and, best effort, cancels the linked GitHub Actions run.
 * GitHub failures are recorded as `metadata.cancel_dispatch_error` and never
 * fail the endpoint.
 */
app.post("/api/jobs/:id/cancel", async (c) => {
  const auth = requireAuth(c);
  if (auth) return auth;
  const { store } = getStore(c.env);
  const job = await store.get(c.req.param("id"));
  if (!job) return jsonError(c, 404, "Job not found");
  if (job.status !== "queued" && job.status !== "running") {
    return jsonError(c, 409, `Job in status '${job.status}' cannot be cancelled`, { job: sanitizeJob(job) });
  }
  const now = new Date().toISOString();
  job.status = "cancelled";
  job.cancelled_at = now;
  job.finished_at = now;
  job.updated_at = now;

  const gh = await cancelGitHubRun(c.env, job);
  if (gh.attempted) {
    job.metadata = gh.ok
      ? { ...(job.metadata || {}), cancel_dispatched: true }
      : { ...(job.metadata || {}), cancel_dispatch_error: gh.error, cancel_dispatch_status: gh.status };
  }

  const saved = await store.save(job);
  return c.json({ ok: true, job: sanitizeJob(saved) });
});

/**
 * Re-queue a failed/cancelled/queued job. Clears `error`, sets `resumed_at`
 * and increments `metadata.resume_count`. Render jobs (type `render`, or any
 * job with resolvable plan info) additionally re-dispatch the GitHub workflow
 * with the same inputs as `/render-dispatch`; dispatch failures never fail the
 * endpoint and are recorded as `metadata.dispatch_error`.
 */
app.post("/api/jobs/:id/resume", async (c) => {
  const auth = requireAuth(c);
  if (auth) return auth;
  const { store } = getStore(c.env);
  const job = await store.get(c.req.param("id"));
  if (!job) return jsonError(c, 404, "Job not found");
  if (job.status !== "failed" && job.status !== "cancelled" && job.status !== "queued") {
    return jsonError(c, 409, `Job in status '${job.status}' cannot be resumed`, { job: sanitizeJob(job) });
  }
  let body: any = {};
  try {
    body = await c.req.json();
  } catch {
    body = {};
  }

  const now = new Date().toISOString();
  const metadata: Record<string, unknown> = { ...(job.metadata || {}) };
  const prevCount = typeof metadata.resume_count === "number" && Number.isFinite(metadata.resume_count) ? metadata.resume_count : 0;
  metadata.resume_count = prevCount + 1;
  metadata.resumed_at = now;
  delete metadata.dispatch_error;
  delete metadata.cancel_dispatch_error;

  job.status = "queued";
  job.error = null;
  job.resumed_at = now;
  job.updated_at = now;
  job.started_at = undefined;
  job.finished_at = undefined;
  job.cancelled_at = undefined;
  job.metadata = metadata;

  const planPath = resolveRenderPlanPath(body, job);
  const isRenderJob = job.type === "render" || Boolean(planPath);
  if (isRenderJob) {
    try {
      const workerUrl = asString(body.worker_url ?? body.workerUrl, asString(c.env.WORKER_URL));
      const dispatch = await dispatchGitHubWorkflow(c.env, job, {
        repo: typeof body.repo === "string" ? body.repo : undefined,
        workflow: typeof body.workflow === "string" ? body.workflow : undefined,
        ref: typeof body.ref === "string" ? body.ref : undefined,
        inputs: {
          plan_path: planPath,
          worker_url: workerUrl,
        },
      });
      job.github = { ...(job.github || {}), dispatch_response: dispatch.body };
      job.metadata = {
        ...(job.metadata || {}),
        last_resume_dispatch_status: dispatch.status,
        last_resume_dispatch_ok: dispatch.ok,
        resumed_dispatched_at: now,
        ...(dispatch.ok ? {} : { dispatch_error: dispatch.body }),
        ...(dispatch.request ? { dispatch_inputs: dispatch.request.inputs } : {}),
      };
    } catch (err) {
      // Network/unexpected error — still return ok:true with the honest error recorded.
      job.metadata = {
        ...(job.metadata || {}),
        dispatch_error: err instanceof Error ? err.message : String(err),
      };
    }
  }

  const saved = await store.save(job);
  return c.json({ ok: true, job: sanitizeJob(saved) });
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

app.post("/api/jobs/:id/render-dispatch", async (c) => {
  const auth = requireAuth(c);
  if (auth) return auth;
  const { store } = getStore(c.env);
  const job = await store.get(c.req.param("id"));
  if (!job) return jsonError(c, 404, "Job not found");
  let body: any = {};
  try { body = await c.req.json(); } catch { body = {}; }

  // Inputs consumed by .github/workflows/render-content-plan.yml:
  // plan_path (repo path to the plan JSON), job_id + job_type (always sent),
  // worker_url (base URL the workflow POSTs /api/jobs/<job_id>/status to).
  const planPath = resolveRenderPlanPath(body, job);
  const workerUrl = asString(body.worker_url ?? body.workerUrl, asString(c.env.WORKER_URL));

  const dispatch = await dispatchGitHubWorkflow(c.env, job, {
    repo: typeof body.repo === "string" ? body.repo : undefined,
    workflow: typeof body.workflow === "string" ? body.workflow : undefined,
    ref: typeof body.ref === "string" ? body.ref : undefined,
    inputs: {
      plan_path: planPath,
      worker_url: workerUrl,
    },
  });
  job.github = {
    ...(job.github || {}),
    repo: dispatch.request?.repo || (typeof body.repo === "string" ? body.repo : job.github?.repo || c.env.GITHUB_REPO),
    workflow: dispatch.request?.workflow || (typeof body.workflow === "string" ? body.workflow : job.github?.workflow || c.env.GITHUB_WORKFLOW),
    ref: dispatch.request?.ref || (typeof body.ref === "string" ? body.ref : job.github?.ref || "master"),
    dispatch_response: dispatch.body,
  };
  job.status = dispatch.ok ? "queued" : job.status;
  job.error = dispatch.ok ? null : job.error;
  job.metadata = {
    ...(job.metadata || {}),
    last_render_dispatch_status: dispatch.status,
    last_render_dispatch_ok: dispatch.ok,
    render_dispatch: true,
    dispatched_at: new Date().toISOString(),
    ...(planPath ? { plan_path: planPath } : {}),
    ...(workerUrl ? { worker_url: workerUrl } : {}),
    ...(dispatch.request ? { dispatch_inputs: dispatch.request.inputs } : {}),
    ...(dispatch.ok ? {} : { render_dispatch_error: dispatch.body }),
  };
  const saved = await store.save(job);
  return c.json({ ok: dispatch.ok, dispatch_status: dispatch.status, dispatch: dispatch.body, inputs: dispatch.request?.inputs || null, job: sanitizeJob(saved) }, dispatch.ok ? 200 : 502);
});

app.post("/api/generate/plan", async (c) => {
  const auth = requireAuth(c);
  if (auth) return auth;
  let body: any = {};
  try { body = await c.req.json(); } catch { return jsonError(c, 400, "Invalid JSON body"); }
  const input = normalizePlanInput(body);
  if (!input.idea) return jsonError(c, 400, "Missing required field: idea");

  const { store: planStore, mode: planMode } = getPlanStore(c.env);
  const providerName = normalizeProviderName(input.provider, c.env);
  const status = getProviderStatus(c.env).find((p) => p.provider === providerName);
  if (!status?.configured) {
    return jsonError(c, 400, `AI provider '${providerName}' is not configured`, {
      provider: providerName,
      required: status?.details,
      providers: getProviderStatus(c.env),
      hint: "Configure provider secrets/bindings (OPENROUTER_API_KEY, NVIDIA_API_KEY, AI binding, or AI_API_KEY+AI_BASE_URL) and retry.",
    });
  }

  const draft = await planStore.create({
    status: "draft",
    input: {
      idea: input.idea,
      audience: input.audience,
      duration: input.duration,
      duration_seconds: input.duration_seconds,
      category: input.category || undefined,
      template_variant: input.template_variant || undefined,
      style_mode: input.style_mode,
      reference_notes: input.reference_notes || undefined,
      aspect_ratio: input.aspect_ratio,
      voiceover: input.voiceover,
      platform: input.platform,
      tone: input.tone,
      language: input.language,
      seo_language: input.seo_language || undefined,
      goal: input.goal,
      brand: input.brand,
      callToAction: input.callToAction,
      extraInstructions: input.extraInstructions,
      provider: providerName,
      model: input.model,
    },
    plan: {},
    provider: { name: providerName, model: input.model },
    metadata: { storage: planMode },
  });

  try {
    const call: DirectorCall = <T>(messages: PromptMessage[], opts?: { maxTokens?: number; temperature?: number }) =>
      generateJSON<T>(c.env, messages, {
        provider: providerName,
        model: input.model,
        temperature: opts?.temperature,
        maxTokens: opts?.maxTokens,
      });

    const run = await runDirector(input, call, {
      onProgress: async (stage, partial) => {
        draft.plan = { ...(draft.plan || {}), ...partial };
        const prior = Array.isArray(draft.metadata?.stages_run)
          ? (draft.metadata!.stages_run as string[])
          : [];
        draft.metadata = {
          ...(draft.metadata || {}),
          generating_stage: stage,
          stages_run: [...prior, stage],
        };
        await planStore.save(draft);
      },
    });

    const coerced = coercePlan(run.plan, input);
    coerced.generation_meta = {
      ...(coerced.generation_meta || {}),
      provider_agnostic: true,
      generated_at: new Date().toISOString(),
      duration_tier: run.duration_tier,
      stages_run: run.stages_run,
      llm_calls: run.llm_calls,
      self_check: run.self_check ?? "unavailable",
      ...(run.fallback_used ? { fallback_used: run.fallback_used } : {}),
      ...(run.errors.length ? { director_errors: run.errors } : {}),
      provider: run.ai?.provider ?? providerName,
      model: run.ai?.model ?? input.model,
    };
    draft.status = "generated";
    draft.plan = coerced;
    if (run.ai) {
      draft.provider = { name: run.ai.provider, model: run.ai.model, base_url: run.ai.baseUrl };
    }
    draft.error = null;
    draft.metadata = {
      ...(draft.metadata || {}),
      ai_provider: run.ai?.provider ?? providerName,
      ai_model: run.ai?.model ?? input.model,
      duration_tier: run.duration_tier,
      llm_calls: run.llm_calls,
      generating_stage: "done",
    };
    const saved = await planStore.save(draft);
    return c.json({ plan: saved, ok: true }, 201);
  } catch (err) {
    draft.status = "failed";
    draft.error = err instanceof Error ? err.message : String(err);
    await planStore.save(draft);
    return jsonError(c, 502, "Plan generation failed", { plan: draft });
  }
});

app.post("/api/generate/scene-assets", async (c) => {
  const auth = requireAuth(c);
  if (auth) return auth;
  let body: any = {};
  try { body = await c.req.json(); } catch { return jsonError(c, 400, "Invalid JSON body"); }
  const planId = asString(body?.plan_id || body?.planId);
  const sceneIds = Array.isArray(body?.scene_ids || body?.sceneIds) ? (body.scene_ids || body.sceneIds).map((x: any) => String(x)) : [];
  const { store: planStore } = getPlanStore(c.env);

  let plan: ContentPlan | null = null;
  if (planId) {
    plan = await planStore.get(planId);
    if (!plan) return jsonError(c, 404, "Plan not found");
  } else if (Array.isArray(body?.scenes)) {
    const input = normalizePlanInput(body?.input || {});
    plan = {
      id: "inline_plan",
      status: "draft",
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      input: { ...input, idea: input.idea || "inline scene assets" },
      plan: { scenes: coerceScenes(body.scenes, input.duration || "") },
    };
  } else {
    return jsonError(c, 400, "Provide plan_id or scenes[]");
  }

  const imageConfigured = Boolean(c.env.IMAGE_API_KEY || c.env.IMAGE_API_BASE_URL);
  const audioConfigured = Boolean(c.env.AUDIO_API_KEY || c.env.AUDIO_API_BASE_URL);
  const requests = buildSceneAssetRequests(plan, sceneIds).map((r) => ({
    ...r,
    image_request: { ...r.image_request, status: imageConfigured ? "ready_for_external_provider" : "prompt_only" },
    audio_request: { ...r.audio_request, status: audioConfigured ? "ready_for_external_provider" : "prompt_only" },
    provider_todos: [
      ...(imageConfigured ? [] : ["Configure IMAGE_API_KEY/IMAGE_API_BASE_URL or connect an external image provider to generate scene images."]),
      ...(audioConfigured ? [] : ["Configure AUDIO_API_KEY/AUDIO_API_BASE_URL or connect an external TTS/music provider to generate narration/SFX."]),
      "Heavy video assembly/rendering does not run on Cloudflare Workers. Use GitHub Actions/self-hosted ffmpeg or an external render API.",
    ],
  }));

  return c.json({
    ok: true,
    plan_id: plan.id,
    scene_count: requests.length,
    media_providers: {
      image: { configured: imageConfigured, mode: imageConfigured ? "external_provider_configured" : "prompts_only" },
      audio: { configured: audioConfigured, mode: audioConfigured ? "external_provider_configured" : "prompts_only" },
      video_render: { configured: false, mode: "dispatch_only", note: "Worker cannot render heavy video; dispatch to GitHub Actions/self-hosted/external API." },
    },
    requests,
    note: "No fake media generation performed. If media API keys are missing, requests contain prompts and provider TODOs.",
  });
});

app.get("/api/plans", async (c) => {
  const { store } = getPlanStore(c.env);
  const plans = await store.list();
  return c.json({ items: plans, count: plans.length });
});

app.get("/api/plans/:id", async (c) => {
  const { store } = getPlanStore(c.env);
  const plan = await store.get(c.req.param("id"));
  if (!plan) return jsonError(c, 404, "Plan not found");
  return c.json({ plan });
});

/* ============================================================================
 * Artifacts (R2 storage, not bound yet — auto-detected via env.ASSETS)
 *
 * Key convention: plans/<plan_id>/<filename>
 *   - GET  /api/artifacts?plan_id=...      list objects under that prefix
 *   - GET  /api/artifacts/download?key=... stream one object (attachment)
 *   - POST /api/artifacts/:plan_id?name=... upload (GitHub Actions pipeline)
 *
 * Without the R2 binding the list answers 200 {items:[]} so the frontend's
 * empty state shows; download/upload answer 404 storage_not_configured.
 * ============================================================================ */

app.get("/api/artifacts", async (c) => {
  const planId = c.req.query("plan_id");
  if (!planId) return jsonError(c, 400, "Missing required query parameter: plan_id");
  if (!isSafeSegment(planId)) return jsonError(c, 400, "Invalid plan_id");
  if (!isStorageConfigured(c.env)) return c.json({ items: [] });
  const items = await listArtifacts(c.env, planId);
  return c.json({ items });
});

app.get("/api/artifacts/download", async (c) => {
  if (!isStorageConfigured(c.env)) return jsonError(c, 404, "storage_not_configured");
  const key = c.req.query("key");
  if (!key || !isSafeKey(key)) {
    return jsonError(c, 400, "invalid_key", { hint: `key must start with ${ARTIFACT_KEY_PREFIX} and contain no '..' segments` });
  }
  const obj = await getArtifact(c.env, key);
  if (!obj) return jsonError(c, 404, "not_found");
  const filename = baseName(key).replace(/["\\\r\n\u0000-\u001f]/g, "_") || "download";
  const headers: Record<string, string> = {
    "Content-Type": obj.httpMetadata?.contentType || contentTypeFor(filename),
    "Content-Disposition": `attachment; filename="${filename}"`,
    "Content-Length": String(obj.size),
    "Cache-Control": "public, max-age=3600",
  };
  return new Response(obj.body, { headers });
});

/**
 * Upload one artifact for a plan (used by the GitHub Actions render workflow).
 * Multipart field `file` (filename used as the object name) or raw body with
 * `?name=<filename>`. Auth: rejected with 404 storage_not_configured when R2 is
 * not bound; when `ARTIFACT_UPLOAD_TOKEN` is set the caller must send header
 * `x-storyforge-token` with the same value (when unset the endpoint accepts
 * any caller — set the secret before exposing this publicly).
 */
app.post("/api/artifacts/:plan_id", async (c) => {
  if (!isStorageConfigured(c.env)) return jsonError(c, 404, "storage_not_configured");
  const planId = c.req.param("plan_id");
  if (!isSafeSegment(planId)) return jsonError(c, 400, "invalid_plan_id");

  const requiredToken = c.env.ARTIFACT_UPLOAD_TOKEN;
  if (requiredToken) {
    const provided = c.req.header("x-storyforge-token") || "";
    if (provided !== requiredToken) {
      return jsonError(c, 401, "unauthorized", { hint: "Send header x-storyforge-token: <ARTIFACT_UPLOAD_TOKEN>" });
    }
  }

  const contentTypeHeader = c.req.header("content-type") || "";
  let name = asString(c.req.query("name"));
  let body: ReadableStream | ArrayBuffer | string | Blob | null = null;
  let uploadType = "";

  if (contentTypeHeader.startsWith("multipart/form-data")) {
    const parsed = await c.req.parseBody();
    const entry = Object.values(parsed).find((v) => typeof v !== "string") as File | undefined;
    if (entry) {
      body = entry;
      name = name || entry.name;
      uploadType = entry.type || "";
    } else {
      const text = Object.values(parsed).find((v) => typeof v === "string");
      if (typeof text === "string") body = text;
    }
  } else {
    body = c.req.raw.body; // raw stream, e.g. POST /api/artifacts/plan_x?name=final.mp4
    uploadType = contentTypeHeader;
  }

  if (!name) {
    return jsonError(c, 400, "missing_name", { hint: "Pass ?name=<filename> or a multipart field named 'file' with a filename" });
  }
  if (body == null) return jsonError(c, 400, "empty_body");

  try {
    const result = await putArtifact(c.env, planId, name, body, uploadType || undefined);
    if ("error" in result) return jsonError(c, 400, result.error);
    return c.json({ ok: true, artifact: result }, 201);
  } catch (err) {
    console.error("POST /api/artifacts upload failed", err);
    return jsonError(c, 500, "upload_failed", { message: err instanceof Error ? err.message : String(err) });
  }
});

app.post("/api/github/commit-plan", async (c) => {
  const auth = requireAuth(c);
  if (auth) return auth;
  let body: any = {};
  try { body = await c.req.json(); } catch { return jsonError(c, 400, "Invalid JSON body"); }
  const planId = asString(body?.plan_id || body?.planId);
  if (!planId) return jsonError(c, 400, "Missing required field: plan_id");
  const { store } = getPlanStore(c.env);
  const plan = await store.get(planId);
  if (!plan) return jsonError(c, 404, "Plan not found");

  const repo = asString(body?.repo, c.env.GITHUB_REPO || "");
  const branch = asString(body?.branch || body?.ref, "master");
  const path = asString(body?.path, `content/plans/${plan.id}.json`);
  const message = asString(body?.message, `chore(content): add generated plan ${plan.id}`);
  if (!repo) return jsonError(c, 400, "GITHUB_REPO is not configured and repo was not provided");

  const content = JSON.stringify(plan, null, 2) + "\n";
  const result = await commitGitHubFile(c.env, { repo, path, content, message, branch });
  if (!result.ok) {
    return c.json({ ok: false, error: "GitHub commit failed", github: result.body, status: result.status, plan }, (result.status >= 400 ? result.status : 502) as any);
  }
  const commitBody = result.body as any;
  plan.status = "committed";
  plan.github = {
    ...(plan.github || {}),
    repo,
    path,
    commit_sha: commitBody?.commit?.sha,
    commit_url: commitBody?.commit?.html_url,
  };
  const saved = await store.save(plan);
  return c.json({ ok: true, plan: saved, github: result.body });
});

app.get("/api/github/status", async (c) => {
  return c.json({ ok: true, github: await getGitHubRepoStatus(c.env), timestamp: new Date().toISOString() });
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
