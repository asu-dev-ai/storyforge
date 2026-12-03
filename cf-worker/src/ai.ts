import type { Env } from "./types";
import type { PromptMessage } from "./prompt-engine";

export type AIProviderName = "openrouter" | "nvidia" | "workers-ai" | "openai-compatible";

export interface AIRequestOptions {
  provider?: string;
  model?: string;
  temperature?: number;
  maxTokens?: number;
  timeoutMs?: number;
  baseUrl?: string; // only used for openai-compatible/generic overrides; ignored for secret-bearing providers unless safe
  /** Constrain the model to emit valid JSON (OpenAI-compatible `response_format`). */
  jsonMode?: boolean;
}

export interface AIResult {
  text: string;
  provider: AIProviderName;
  model: string;
  baseUrl?: string;
  raw?: unknown;
}

export interface ProviderStatus {
  configured: boolean;
  provider: AIProviderName;
  model?: string;
  baseUrl?: string;
  details: string;
}

function clean(v: unknown): string {
  return typeof v === "string" ? v.trim() : "";
}

export function normalizeProviderName(value: unknown, env: Env): AIProviderName {
  const raw = clean(value || env.AI_PROVIDER).toLowerCase();
  if (raw === "openrouter") return "openrouter";
  if (raw === "nvidia" || raw === "nvidia-nim" || raw === "nim") return "nvidia";
  if (raw === "workers-ai" || raw === "workers_ai" || raw === "cloudflare" || raw === "cloudflare-workers-ai") return "workers-ai";
  if (raw === "openai-compatible" || raw === "openai_compatible" || raw === "generic" || raw === "openai") return "openai-compatible";
  // auto-detect by available secrets/bindings
  if (clean(env.OPENROUTER_API_KEY)) return "openrouter";
  if (clean(env.NVIDIA_API_KEY)) return "nvidia";
  if (clean(env.AI_API_KEY) && clean(env.AI_BASE_URL)) return "openai-compatible";
  if (env.AI) return "workers-ai";
  return "openrouter"; // default; will error clearly if unconfigured
}

function defaultModel(provider: AIProviderName, env: Env, override?: string): string {
  const m = clean(override || env.AI_MODEL);
  if (m) return m;
  switch (provider) {
    case "openrouter":
      return "openai/gpt-4o-mini";
    case "nvidia":
      return "meta/llama-3.1-70b-instruct";
    case "workers-ai":
      return "@cf/meta/llama-3.1-8b-instruct";
    case "openai-compatible":
      return "gpt-4o-mini";
  }
}

function providerBaseUrl(provider: AIProviderName, env: Env, override?: string): string | undefined {
  const o = clean(override);
  switch (provider) {
    case "openrouter":
      return clean(env.OPENROUTER_BASE_URL) || "https://openrouter.ai/api/v1";
    case "nvidia":
      return clean(env.NVIDIA_BASE_URL) || "https://integrate.api.nvidia.com/v1";
    case "openai-compatible":
      return o || clean(env.AI_BASE_URL) || undefined;
    case "workers-ai":
      return undefined;
  }
}

export function getProviderStatus(env: Env, requested?: string): ProviderStatus[] {
  const providers: AIProviderName[] = ["openrouter", "nvidia", "workers-ai", "openai-compatible"];
  return providers.map((provider) => {
    const model = defaultModel(provider, env);
    const baseUrl = providerBaseUrl(provider, env);
    if (provider === "openrouter") {
      const configured = Boolean(clean(env.OPENROUTER_API_KEY));
      return { provider, configured, model, baseUrl, details: configured ? "OPENROUTER_API_KEY configured" : "Missing OPENROUTER_API_KEY" };
    }
    if (provider === "nvidia") {
      const configured = Boolean(clean(env.NVIDIA_API_KEY));
      return { provider, configured, model, baseUrl, details: configured ? "NVIDIA_API_KEY configured" : "Missing NVIDIA_API_KEY" };
    }
    if (provider === "workers-ai") {
      const configured = Boolean(env.AI);
      return { provider, configured, model, details: configured ? "AI binding configured" : "Missing AI binding (optional)" };
    }
    const configured = Boolean(clean(env.AI_API_KEY) && clean(env.AI_BASE_URL));
    return { provider, configured, model, baseUrl, details: configured ? "AI_API_KEY + AI_BASE_URL configured" : "Missing AI_API_KEY or AI_BASE_URL" };
  }).filter((p) => !requested || p.provider === normalizeProviderName(requested, env));
}

async function fetchWithTimeout(url: string, init: RequestInit, timeoutMs: number): Promise<Response> {
  const controller = new AbortController();
  const t = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } finally {
    clearTimeout(t);
  }
}

function extractChatText(data: any): string {
  const choice = data?.choices?.[0];
  const msg = choice?.message;
  if (typeof msg?.content === "string") return msg.content;
  if (Array.isArray(msg?.content)) {
    return msg.content.map((p: any) => (typeof p?.text === "string" ? p.text : typeof p?.content === "string" ? p.content : "")).join("\n").trim();
  }
  if (typeof data?.output_text === "string") return data.output_text;
  if (typeof data?.response === "string") return data.response;
  return "";
}

async function generateOpenAICompatible(
  provider: AIProviderName,
  env: Env,
  messages: PromptMessage[],
  opts: AIRequestOptions,
): Promise<AIResult> {
  const model = defaultModel(provider, env, opts.model);
  const baseUrl = providerBaseUrl(provider, env, opts.baseUrl);
  if (!baseUrl) {
    throw new Error(`${provider} requires a base URL. Set AI_BASE_URL for openai-compatible providers.`);
  }

  let apiKey = "";
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (provider === "openrouter") {
    apiKey = clean(env.OPENROUTER_API_KEY);
    if (!apiKey) throw new Error("OPENROUTER_API_KEY is not configured");
    headers.Authorization = `Bearer ${apiKey}`;
    headers["HTTP-Referer"] = "https://storyforge-control-plane.workers.dev";
    headers["X-Title"] = "Storyforge Control Plane";
  } else if (provider === "nvidia") {
    apiKey = clean(env.NVIDIA_API_KEY);
    if (!apiKey) throw new Error("NVIDIA_API_KEY is not configured");
    headers.Authorization = `Bearer ${apiKey}`;
  } else {
    apiKey = clean(env.AI_API_KEY);
    if (!apiKey) throw new Error("AI_API_KEY is not configured for openai-compatible provider");
    headers.Authorization = `Bearer ${apiKey}`;
  }

  const url = `${baseUrl.replace(/\/$/, "")}/chat/completions`;
  const body = {
    model,
    messages,
    temperature: typeof opts.temperature === "number" ? opts.temperature : 0.7,
    max_tokens: typeof opts.maxTokens === "number" ? opts.maxTokens : 4000,
    stream: false,
  };
  // Constrain output to valid JSON when the caller needs structured data.
  if (opts.jsonMode) {
    (body as Record<string, unknown>).response_format = { type: "json_object" };
  }
  const res = await fetchWithTimeout(url, { method: "POST", headers, body: JSON.stringify(body) }, opts.timeoutMs ?? 90000);
  const rawText = await res.text();
  let data: any = null;
  try { data = rawText ? JSON.parse(rawText) : null; } catch { data = { raw: rawText }; }
  if (!res.ok) {
    const msg = data?.error?.message || data?.error || data?.message || rawText || `HTTP ${res.status}`;
    throw new Error(`${provider} request failed (${res.status}): ${typeof msg === "string" ? msg : JSON.stringify(msg)}`);
  }
  const text = extractChatText(data).trim();
  if (!text) throw new Error(`${provider} returned an empty response`);
  return { text, provider, model, baseUrl, raw: data };
}

async function generateWorkersAI(env: Env, messages: PromptMessage[], opts: AIRequestOptions): Promise<AIResult> {
  if (!env.AI) throw new Error("Workers AI binding (AI) is not configured");
  const model = defaultModel("workers-ai", env, opts.model);
  const aiAny = env.AI as any;
  let raw: any;
  if (typeof aiAny.run === "function") {
    // Try chat messages format first; fallback to prompt.
    try {
      raw = await aiAny.run(model, {
        messages,
        temperature: typeof opts.temperature === "number" ? opts.temperature : 0.7,
        max_tokens: typeof opts.maxTokens === "number" ? opts.maxTokens : 4000,
      });
    } catch (e) {
      const prompt = messages.map((m) => `${m.role.toUpperCase()}:\n${m.content}`).join("\n\n");
      raw = await aiAny.run(model, { prompt });
    }
  } else {
    throw new Error("Workers AI binding does not support run()");
  }
  const text = typeof raw?.response === "string"
    ? raw.response
    : typeof raw?.result === "string"
      ? raw.result
      : extractChatText(raw) || (typeof raw === "string" ? raw : "");
  if (!text.trim()) throw new Error("Workers AI returned an empty response");
  return { text: text.trim(), provider: "workers-ai", model, raw };
}

export async function generateText(env: Env, messages: PromptMessage[], opts: AIRequestOptions = {}): Promise<AIResult> {
  const provider = normalizeProviderName(opts.provider, env);
  if (provider === "workers-ai") return generateWorkersAI(env, messages, opts);
  return generateOpenAICompatible(provider, env, messages, opts);
}

export function extractJsonObject(text: string): unknown {
  const trimmed = text.trim();
  // direct parse
  try { return JSON.parse(trimmed); } catch {}
  // fenced block
  const fence = trimmed.match(/```(?:json)?\s*([\s\S]*?)```/i);
  if (fence?.[1]) {
    try { return JSON.parse(fence[1].trim()); } catch {}
  }
  // first {...} or [...]
  const firstObj = trimmed.indexOf("{");
  const firstArr = trimmed.indexOf("[");
  let start = -1;
  let open = "";
  let close = "";
  if (firstArr !== -1 && (firstObj === -1 || firstArr < firstObj)) { start = firstArr; open = "["; close = "]"; }
  else if (firstObj !== -1) { start = firstObj; open = "{"; close = "}"; }
  if (start !== -1) {
    let depth = 0;
    let inString = false;
    let escape = false;
    for (let i = start; i < trimmed.length; i++) {
      const ch = trimmed[i];
      if (inString) {
        if (escape) escape = false;
        else if (ch === "\\") escape = true;
        else if (ch === '"') inString = false;
        continue;
      }
      if (ch === '"') { inString = true; continue; }
      if (ch === open) depth++;
      if (ch === close) {
        depth--;
        if (depth === 0) {
          const slice = trimmed.slice(start, i + 1);
          return JSON.parse(slice);
        }
      }
    }
  }
  throw new Error("AI response was not valid JSON");
}

export async function generateJSON<T = unknown>(env: Env, messages: PromptMessage[], opts: AIRequestOptions = {}): Promise<{ data: T; ai: AIResult }> {
  const first = await generateText(env, messages, { ...opts, jsonMode: true });
  try {
    return { data: extractJsonObject(first.text) as T, ai: first };
  } catch (err) {
    // one repair attempt
    const repairMessages: PromptMessage[] = [
      { role: "system", content: "You convert text into valid JSON. Return ONLY valid JSON. No markdown fences, no commentary." },
      { role: "user", content: `Convert the following into valid JSON. Preserve all information. If it is already almost JSON, fix syntax only.\n\n${first.text}` },
    ];
    const second = await generateText(env, repairMessages, { ...opts, temperature: 0, jsonMode: true });
    const data = extractJsonObject(second.text) as T;
    return { data, ai: { ...second, raw: { first: first.raw, repair: second.raw } } };
  }
}
