import type { Env } from "./types";

/**
 * Render artifact storage (R2).
 *
 * Key convention: `plans/<plan_id>/<filename>` (documented in README.md and
 * docs/CLOUDFLARE_DEPLOY.md). The R2 bucket is bound as `env.ASSETS`
 * (`[[r2_buckets]] binding = "ASSETS"` in wrangler.toml) and is NOT bound yet,
 * so every route here degrades gracefully while storage is not configured:
 *   - list    -> 200 { items: [] }   (frontend shows its friendly empty state)
 *   - download/upload -> 404 { error: "storage_not_configured" }
 */

/** All artifact keys must live under this prefix (traversal guard). */
export const ARTIFACT_KEY_PREFIX = "plans/";

type ArtifactType = "video" | "image" | "audio" | "other";

const EXT_TO_TYPE: Record<string, ArtifactType> = {
  mp4: "video", webm: "video", mov: "video",
  png: "image", jpg: "image", jpeg: "image", webp: "image", gif: "image",
  mp3: "audio", wav: "audio", ogg: "audio", m4a: "audio", flac: "audio",
};

const EXT_TO_CONTENT_TYPE: Record<string, string> = {
  mp4: "video/mp4", webm: "video/webm", mov: "video/quicktime",
  png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp", gif: "image/gif",
  mp3: "audio/mpeg", wav: "audio/wav", ogg: "audio/ogg", m4a: "audio/mp4", flac: "audio/flac",
  json: "application/json", srt: "application/x-subrip", vtt: "text/vtt", txt: "text/plain",
  pdf: "application/pdf", zip: "application/zip",
};

/** One entry of GET /api/artifacts — the shape the frontend consumes. */
export interface ArtifactItem {
  key: string;
  type: ArtifactType;
  name: string;
  size: number;
  content_type: string;
  url: string;
  created_at: string;
}

function extensionOf(name: string): string {
  const i = name.lastIndexOf(".");
  return i > 0 ? name.slice(i + 1).toLowerCase() : "";
}

export function artifactTypeFor(name: string): ArtifactType {
  return EXT_TO_TYPE[extensionOf(name)] || "other";
}

export function contentTypeFor(name: string, fallback = "application/octet-stream"): string {
  return EXT_TO_CONTENT_TYPE[extensionOf(name)] || fallback;
}

/** File name portion of an object key. */
export function baseName(key: string): string {
  const parts = key.split("/");
  return parts[parts.length - 1] || key;
}

export function downloadUrlFor(key: string): string {
  return `/api/artifacts/download?key=${encodeURIComponent(key)}`;
}

/**
 * A single path segment (plan id or file name): non-empty, no separators, no
 * `.`/`..`, no control characters. Keeps uploads flat under the plan prefix.
 */
export function isSafeSegment(value: unknown): value is string {
  if (typeof value !== "string") return false;
  const v = value.trim();
  if (!v || v.length > 255) return false;
  if (v === "." || v === "..") return false;
  if (/[\\/\u0000-\u001f]/.test(v)) return false;
  if (v.includes("..")) return false;
  return true;
}

/** Full object key: must start with `plans/` and contain only safe segments. */
export function isSafeKey(key: unknown): key is string {
  if (typeof key !== "string") return false;
  if (key.length > 512) return false;
  if (!key.startsWith(ARTIFACT_KEY_PREFIX)) return false;
  const segments = key.slice(ARTIFACT_KEY_PREFIX.length).split("/");
  if (!segments.length || segments.some((s) => !isSafeSegment(s))) return false;
  return true;
}

export function isStorageConfigured(env: Env): boolean {
  return Boolean(env.ASSETS);
}

function toItem(obj: {
  key: string;
  size: number;
  uploaded: Date;
  httpMetadata?: { contentType?: string };
}): ArtifactItem {
  const name = baseName(obj.key);
  return {
    key: obj.key,
    type: artifactTypeFor(name),
    name,
    size: obj.size,
    content_type: obj.httpMetadata?.contentType || contentTypeFor(name),
    url: downloadUrlFor(obj.key),
    created_at: obj.uploaded.toISOString(),
  };
}

/**
 * List every object under `plans/<plan_id>/` (recursive), newest records are
 * just appended in key order; caps pagination at 10 pages (~10k objects).
 */
export async function listArtifacts(env: Env, planId: string): Promise<ArtifactItem[]> {
  const assets = env.ASSETS;
  if (!assets) return [];
  const prefix = `${ARTIFACT_KEY_PREFIX}${planId}/`;
  const items: ArtifactItem[] = [];
  let cursor: string | undefined;
  for (let page = 0; page < 10; page++) {
    const res = await assets.list({ prefix, cursor, include: ["httpMetadata"] });
    for (const obj of res.objects) {
      // Skip folder placeholder keys like `plans/<id>/sub/`.
      if (obj.key.endsWith("/") || obj.key === prefix) continue;
      items.push(toItem(obj));
    }
    if (!res.truncated || !res.cursor) break;
    cursor = res.cursor;
  }
  return items;
}

/** Fetch object metadata + stream; null when the key does not exist. */
export async function getArtifact(env: Env, key: string) {
  if (!env.ASSETS) return null;
  return env.ASSETS.get(key);
}

/**
 * Store one artifact at `plans/<plan_id>/<filename>`.
 * `filename` is flattened to its basename (sub-directories are not created).
 */
export async function putArtifact(
  env: Env,
  planId: string,
  filename: string,
  body: ReadableStream | ArrayBuffer | ArrayBufferView | string | Blob | null,
  contentType?: string,
): Promise<{ key: string; name: string; size: number; content_type: string; type: ArtifactType; url: string; created_at: string } | { error: string }> {
  const assets = env.ASSETS;
  if (!assets) return { error: "storage_not_configured" };
  if (!isSafeSegment(planId)) return { error: "invalid_plan_id" };
  const name = baseName(filename.trim());
  if (!isSafeSegment(name)) return { error: "invalid_name" };
  if (body == null) return { error: "empty_body" };

  const key = `${ARTIFACT_KEY_PREFIX}${planId}/${name}`;
  const type = artifactTypeFor(name);
  const resolvedType = contentType || contentTypeFor(name, "application/octet-stream");
  const stored = await assets.put(key, body, { httpMetadata: { contentType: resolvedType } });
  const item = toItem({ key: stored.key, size: stored.size, uploaded: stored.uploaded, httpMetadata: { contentType: resolvedType } });
  return { ...item, type };
}
