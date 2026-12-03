import type { Env, JobRecord, JobStatus } from "./types";

export async function verifyGitHubSignature(
  rawBody: string,
  signatureHeader: string | null,
  secret: string,
): Promise<boolean> {
  if (!signatureHeader?.startsWith("sha256=")) return false;
  const expectedHex = signatureHeader.slice("sha256=".length);
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey(
    "raw",
    enc.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const sig = await crypto.subtle.sign("HMAC", key, enc.encode(rawBody));
  const actualHex = Array.from(new Uint8Array(sig))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
  // constant-time compare
  if (actualHex.length !== expectedHex.length) return false;
  let diff = 0;
  for (let i = 0; i < actualHex.length; i++) diff |= actualHex.charCodeAt(i) ^ expectedHex.charCodeAt(i);
  return diff === 0;
}

export function mapWorkflowStatus(action: string | undefined, run: any): { status: JobStatus; error?: string | null } | null {
  if (!run || typeof run !== "object") return null;
  const runStatus = String(run.status || "").toLowerCase();
  const conclusion = String(run.conclusion || "").toLowerCase();
  if (runStatus === "queued" || runStatus === "requested" || runStatus === "waiting" || runStatus === "pending") {
    return { status: "queued" };
  }
  if (runStatus === "in_progress") {
    return { status: "running" };
  }
  if (runStatus === "completed") {
    if (conclusion === "success") return { status: "completed", error: null };
    if (conclusion === "cancelled") return { status: "cancelled", error: "GitHub workflow cancelled" };
    return { status: "failed", error: `GitHub workflow concluded: ${conclusion || "unknown"}` };
  }
  return null;
}

export function extractJobIdFromWebhook(payload: any): string | null {
  const candidates = [
    payload?.job_id,
    payload?.client_payload?.job_id,
    payload?.workflow_run?.name,
    payload?.workflow_job?.name,
  ];
  for (const c of candidates) {
    if (typeof c === "string") {
      const m = c.match(/job_[a-f0-9]{12}/i);
      if (m) return m[0];
    }
  }
  return null;
}

export interface DispatchOptions {
  ref?: string;
  workflow?: string;
  repo?: string;
  /**
   * Extra workflow_dispatch inputs. Keys with empty values are dropped.
   * GitHub rejects inputs the target workflow does not declare (422
   * "Unexpected inputs provided"), so only send inputs the workflow defines.
   */
  inputs?: Record<string, string | undefined | null>;
}

export interface DispatchResult {
  ok: boolean;
  status: number;
  body: unknown;
  /** Resolved request actually sent to the GitHub API (no secrets). */
  request?: {
    repo: string;
    workflow: string;
    ref: string;
    inputs: Record<string, string>;
  };
}

export async function dispatchGitHubWorkflow(
  env: Env,
  job: JobRecord,
  opts: DispatchOptions = {},
): Promise<DispatchResult> {
  const token = env.GITHUB_TOKEN;
  const repo = opts.repo || job.github?.repo || env.GITHUB_REPO;
  const workflow = opts.workflow || job.github?.workflow || env.GITHUB_WORKFLOW || "factory-render.yml";
  const ref = opts.ref || job.github?.ref || "master";
  if (!token) return { ok: false, status: 400, body: { error: "GITHUB_TOKEN secret is not configured" } };
  if (!repo) return { ok: false, status: 400, body: { error: "GITHUB_REPO is not configured" } };

  // Base inputs are always sent for backwards compatibility; callers can add more
  // (e.g. plan_path + worker_url for render-content-plan.yml).
  const inputs: Record<string, string> = {
    job_id: job.id,
    job_type: job.type,
  };
  for (const [key, value] of Object.entries(opts.inputs || {})) {
    const v = typeof value === "string" ? value.trim() : "";
    if (v) inputs[key] = v;
  }

  const url = `https://api.github.com/repos/${repo}/actions/workflows/${encodeURIComponent(workflow)}/dispatches`;
  const res = await fetch(url, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "application/vnd.github+json",
      "Content-Type": "application/json",
      "User-Agent": "storyforge-cf-worker",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    body: JSON.stringify({
      ref,
      inputs,
    }),
  });
  let body: unknown = null;
  const text = await res.text();
  try { body = text ? JSON.parse(text) : { ok: res.ok }; } catch { body = { raw: text }; }
  return { ok: res.ok, status: res.status, body, request: { repo, workflow, ref, inputs } };
}

function githubHeaders(token: string): Record<string, string> {
  return {
    Authorization: `Bearer ${token}`,
    Accept: "application/vnd.github+json",
    "Content-Type": "application/json",
    "User-Agent": "storyforge-cf-worker",
    "X-GitHub-Api-Version": "2022-11-28",
  };
}

function encodeBase64Utf8(text: string): string {
  const bytes = new TextEncoder().encode(text);
  let binary = "";
  for (const b of bytes) binary += String.fromCharCode(b);
  return btoa(binary);
}

export function getGitHubRepoStatus(env: Env): Record<string, unknown> {
  return {
    configured: Boolean(env.GITHUB_TOKEN),
    token_configured: Boolean(env.GITHUB_TOKEN),
    repo: env.GITHUB_REPO || null,
    workflow: env.GITHUB_WORKFLOW || null,
    webhook_secret_configured: Boolean(env.GITHUB_WEBHOOK_SECRET),
    capabilities: {
      workflow_dispatch: Boolean(env.GITHUB_TOKEN && env.GITHUB_REPO),
      contents_read_write: Boolean(env.GITHUB_TOKEN && env.GITHUB_REPO),
    },
  };
}

export async function readGitHubFile(
  env: Env,
  opts: { repo?: string; path: string; ref?: string },
): Promise<{ ok: boolean; status: number; body: unknown }> {
  const token = env.GITHUB_TOKEN;
  const repo = opts.repo || env.GITHUB_REPO;
  if (!token) return { ok: false, status: 400, body: { error: "GITHUB_TOKEN secret is not configured" } };
  if (!repo) return { ok: false, status: 400, body: { error: "GITHUB_REPO is not configured" } };
  const path = opts.path.replace(/^\/+/, "");
  const url = `https://api.github.com/repos/${repo}/contents/${encodeURIComponent(path).replace(/%2F/g, "/")}${opts.ref ? `?ref=${encodeURIComponent(opts.ref)}` : ""}`;
  const res = await fetch(url, { headers: githubHeaders(token) });
  const text = await res.text();
  let body: unknown = null;
  try { body = text ? JSON.parse(text) : null; } catch { body = { raw: text }; }
  return { ok: res.ok, status: res.status, body };
}

export async function commitGitHubFile(
  env: Env,
  opts: { repo?: string; path: string; content: string; message: string; branch?: string; sha?: string },
): Promise<{ ok: boolean; status: number; body: unknown }> {
  const token = env.GITHUB_TOKEN;
  const repo = opts.repo || env.GITHUB_REPO;
  if (!token) return { ok: false, status: 400, body: { error: "GITHUB_TOKEN secret is not configured" } };
  if (!repo) return { ok: false, status: 400, body: { error: "GITHUB_REPO is not configured" } };
  const path = opts.path.replace(/^\/+/, "");
  const branch = opts.branch || "master";
  // Auto-detect existing sha if not provided
  let sha = opts.sha;
  if (!sha) {
    const existing = await readGitHubFile(env, { repo, path, ref: branch });
    if (existing.ok && existing.body && typeof existing.body === "object" && "sha" in (existing.body as any)) {
      sha = String((existing.body as any).sha);
    }
  }
  const url = `https://api.github.com/repos/${repo}/contents/${encodeURIComponent(path).replace(/%2F/g, "/")}`;
  const payload: Record<string, unknown> = {
    message: opts.message,
    content: encodeBase64Utf8(opts.content),
    branch,
  };
  if (sha) payload.sha = sha;
  const res = await fetch(url, { method: "PUT", headers: githubHeaders(token), body: JSON.stringify(payload) });
  const text = await res.text();
  let body: unknown = null;
  try { body = text ? JSON.parse(text) : null; } catch { body = { raw: text }; }
  return { ok: res.ok, status: res.status, body };
}
