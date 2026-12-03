export type JobStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export interface JobRecord {
  id: string;
  status: JobStatus;
  type: string;
  payload: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  started_at?: string;
  finished_at?: string;
  /** Set by POST /api/jobs/:id/cancel when the job is cancelled. */
  cancelled_at?: string;
  /** Set by POST /api/jobs/:id/resume each time the job is re-queued. */
  resumed_at?: string;
  error?: string | null;
  attempts: number;
  max_retries: number;
  github?: {
    repo?: string;
    workflow?: string;
    ref?: string;
    run_id?: number;
    run_url?: string;
    dispatch_response?: unknown;
    last_webhook_event?: string;
    last_webhook_at?: string;
  };
  metadata?: Record<string, unknown>;
}

export interface Env {
  JOBS_KV?: KVNamespace;
  /**
   * R2 bucket binding for render artifacts (`GET/POST /api/artifacts`).
   * NOT declared in wrangler.toml yet (bucket does not exist); all artifact
   * routes degrade gracefully when the binding is missing. Add later with
   * `[[r2_buckets]] binding = "ASSETS"` — the code auto-detects it.
   */
  ASSETS?: R2Bucket;
  AI?: Ai;
  ENVIRONMENT?: string;
  CORS_ORIGIN?: string;
  GITHUB_TOKEN?: string;
  GITHUB_WEBHOOK_SECRET?: string;
  GITHUB_REPO?: string;
  GITHUB_WORKFLOW?: string;
  /** Public base URL of this Worker, used as the default status-callback target. */
  WORKER_URL?: string;
  API_AUTH_TOKEN?: string;
  /**
   * Optional upload token for `POST /api/artifacts/:plan_id` (header
   * `x-storyforge-token`). When unset the upload endpoint accepts any caller —
   * only safe because uploads are also rejected unless the R2 binding exists.
   */
  ARTIFACT_UPLOAD_TOKEN?: string;
  // AI provider config (secrets via `wrangler secret put`)
  AI_PROVIDER?: string; // openrouter | nvidia | workers-ai | openai-compatible
  OPENROUTER_API_KEY?: string;
  NVIDIA_API_KEY?: string;
  AI_API_KEY?: string; // generic OpenAI-compatible key
  AI_BASE_URL?: string; // generic OpenAI-compatible base URL
  OPENROUTER_BASE_URL?: string;
  NVIDIA_BASE_URL?: string;
  AI_MODEL?: string; // default model override
  // Optional external media providers for scene asset generation
  IMAGE_API_KEY?: string;
  IMAGE_API_BASE_URL?: string;
  AUDIO_API_KEY?: string;
  AUDIO_API_BASE_URL?: string;
}

export interface JobStore {
  create(input: Partial<JobRecord> & { type?: string; payload?: Record<string, unknown> }): Promise<JobRecord>;
  list(): Promise<JobRecord[]>;
  get(id: string): Promise<JobRecord | null>;
  save(job: JobRecord): Promise<JobRecord>;
}

export type PlanStatus = "draft" | "generated" | "committed" | "failed";

export type AspectRatio = "16:9" | "9:16";
export type StyleMode = "reference" | "dynamic";
export type VoiceoverStatus = "available" | "coming_soon";

/** Resolved voiceover configuration attached to a plan request/response. */
export interface VoiceoverConfig {
  /** BCP-47-ish language code. Only "en" is currently available for synthesis. */
  language: string;
  provider?: string;
  voice?: string;
  /** Fish Audio reference/voicebook id (public config, not a secret). */
  reference_id?: string;
  model?: string;
  status: VoiceoverStatus;
}

/** Static entry served by GET /api/voiceover/providers (no secrets). */
export interface VoiceoverProviderInfo {
  language: string;
  label: string;
  voice?: string;
  provider?: string;
  model?: string;
  status: VoiceoverStatus;
}

export interface ScenePlan {
  id: string;
  index: number;
  title: string;
  duration_seconds: number;
  narration: string;
  visual_prompt: string;
  image_prompt: string;
  motion_camera: string;
  sfx_music_cue: string;
  on_screen_text: string;
  voiceover_notes?: string;
}

export interface SeoPackage {
  title: string;
  description: string;
  tags: string[];
  hashtags: string[];
  chapters: Array<{ time: string; title: string }>;
}

export interface ContentPlan {
  id: string;
  status: PlanStatus;
  created_at: string;
  updated_at: string;
  input: {
    idea: string;
    audience?: string;
    duration?: string;
    /** Target total duration in seconds (clamped 30..1200). */
    duration_seconds?: number;
    /** history | technology | business_finance | science | biography | free text. */
    category?: string;
    template_variant?: string;
    style_mode?: StyleMode;
    reference_notes?: string;
    aspect_ratio?: AspectRatio;
    voiceover?: VoiceoverConfig;
    platform?: string;
    tone?: string;
    language?: string;
    seo_language?: string;
    provider?: string;
    model?: string;
    [key: string]: unknown;
  };
  plan: {
    idea_summary?: string;
    angle?: string;
    target_audience?: string;
    hook?: string;
    title_options?: string[];
    thumbnail_prompt?: string;
    script?: string;
    scenes?: ScenePlan[];
    seo?: SeoPackage;
    voiceover_script?: string;
    /** Echo of the resolved voiceover config used for this plan. */
    voiceover?: VoiceoverConfig;
    aspect_ratio?: AspectRatio;
    category?: string;
    style_mode?: StyleMode;
    duration_seconds?: number;
    music_sfx_notes?: string;
    captions?: string[];
    generation_meta?: Record<string, unknown>;
    [key: string]: unknown;
  };
  provider?: {
    name?: string;
    model?: string;
    base_url?: string;
  };
  error?: string | null;
  github?: {
    repo?: string;
    path?: string;
    commit_sha?: string;
    commit_url?: string;
  };
  metadata?: Record<string, unknown>;
}
