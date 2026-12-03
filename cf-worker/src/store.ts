import type { Env, JobRecord, JobStatus, JobStore } from "./types";

const JOB_PREFIX = "job:";
const INDEX_KEY = "jobs:index";
const memory = new Map<string, JobRecord>();
let memoryIndex: string[] = [];

function nowIso(): string {
  return new Date().toISOString();
}

function makeId(): string {
  return `job_${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`;
}

function normalizeStatus(status: unknown): JobStatus {
  const s = String(status || "queued").toLowerCase();
  if (s === "queued" || s === "running" || s === "completed" || s === "failed" || s === "cancelled") return s;
  return "queued";
}

function asJob(input: Partial<JobRecord>): JobRecord {
  const now = nowIso();
  const created = typeof input.created_at === "string" ? input.created_at : now;
  const status = normalizeStatus(input.status);
  return {
    id: typeof input.id === "string" && input.id ? input.id : makeId(),
    status,
    type: typeof input.type === "string" && input.type ? input.type : "render",
    payload: input.payload && typeof input.payload === "object" ? (input.payload as Record<string, unknown>) : {},
    created_at: created,
    updated_at: typeof input.updated_at === "string" ? input.updated_at : now,
    started_at: typeof input.started_at === "string" ? input.started_at : undefined,
    finished_at: typeof input.finished_at === "string" ? input.finished_at : undefined,
    cancelled_at: typeof input.cancelled_at === "string" ? input.cancelled_at : undefined,
    resumed_at: typeof input.resumed_at === "string" ? input.resumed_at : undefined,
    error: input.error == null ? null : String(input.error),
    attempts: Number.isFinite(input.attempts) ? Number(input.attempts) : 0,
    max_retries: Number.isFinite(input.max_retries) ? Number(input.max_retries) : 2,
    github: input.github && typeof input.github === "object" ? input.github : undefined,
    metadata: input.metadata && typeof input.metadata === "object" ? input.metadata : undefined,
  };
}

async function readIndex(kv: KVNamespace): Promise<string[]> {
  const raw = await kv.get(INDEX_KEY);
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter((x): x is string => typeof x === "string") : [];
  } catch {
    return [];
  }
}

async function writeIndex(kv: KVNamespace, ids: string[]): Promise<void> {
  await kv.put(INDEX_KEY, JSON.stringify(Array.from(new Set(ids))));
}

class KvJobStore implements JobStore {
  constructor(private kv: KVNamespace) {}

  async create(input: Partial<JobRecord>): Promise<JobRecord> {
    const job = asJob({ ...input, created_at: nowIso(), updated_at: nowIso() });
    const existing = await this.kv.get(`${JOB_PREFIX}${job.id}`);
    if (existing) throw new Error(`Job already exists: ${job.id}`);
    await this.kv.put(`${JOB_PREFIX}${job.id}`, JSON.stringify(job));
    const index = await readIndex(this.kv);
    index.unshift(job.id);
    await writeIndex(this.kv, index);
    return job;
  }

  async list(): Promise<JobRecord[]> {
    const index = await readIndex(this.kv);
    const jobs: JobRecord[] = [];
    for (const id of index) {
      const raw = await this.kv.get(`${JOB_PREFIX}${id}`);
      if (!raw) continue;
      try {
        jobs.push(asJob(JSON.parse(raw) as Partial<JobRecord>));
      } catch {
        // skip malformed record
      }
    }
    jobs.sort((a, b) => (a.created_at < b.created_at ? 1 : a.created_at > b.created_at ? -1 : 0));
    return jobs;
  }

  async get(id: string): Promise<JobRecord | null> {
    const raw = await this.kv.get(`${JOB_PREFIX}${id}`);
    if (!raw) return null;
    try {
      return asJob(JSON.parse(raw) as Partial<JobRecord>);
    } catch {
      return null;
    }
  }

  async save(job: JobRecord): Promise<JobRecord> {
    const next = { ...asJob(job), updated_at: nowIso() };
    await this.kv.put(`${JOB_PREFIX}${next.id}`, JSON.stringify(next));
    const index = await readIndex(this.kv);
    if (!index.includes(next.id)) {
      index.unshift(next.id);
      await writeIndex(this.kv, index);
    }
    return next;
  }
}

class MemoryJobStore implements JobStore {
  async create(input: Partial<JobRecord>): Promise<JobRecord> {
    const job = asJob({ ...input, created_at: nowIso(), updated_at: nowIso() });
    if (memory.has(job.id)) throw new Error(`Job already exists: ${job.id}`);
    memory.set(job.id, job);
    memoryIndex = [job.id, ...memoryIndex.filter((id) => id !== job.id)];
    return structuredClone(job);
  }

  async list(): Promise<JobRecord[]> {
    const jobs = memoryIndex
      .map((id) => memory.get(id))
      .filter((j): j is JobRecord => Boolean(j))
      .map((j) => structuredClone(j));
    jobs.sort((a, b) => (a.created_at < b.created_at ? 1 : a.created_at > b.created_at ? -1 : 0));
    return jobs;
  }

  async get(id: string): Promise<JobRecord | null> {
    const job = memory.get(id);
    return job ? structuredClone(job) : null;
  }

  async save(job: JobRecord): Promise<JobRecord> {
    const next = { ...asJob(job), updated_at: nowIso() };
    memory.set(next.id, next);
    if (!memoryIndex.includes(next.id)) memoryIndex.unshift(next.id);
    return structuredClone(next);
  }
}

const memoryStore = new MemoryJobStore();

export function getStore(env: Env): { store: JobStore; mode: "kv" | "memory" } {
  if (env.JOBS_KV) return { store: new KvJobStore(env.JOBS_KV), mode: "kv" };
  return { store: memoryStore, mode: "memory" };
}

export function storageWarning(mode: "kv" | "memory"): string | null {
  if (mode === "memory") {
    return "Using in-memory job storage. Data is ephemeral and per-isolate. Configure JOBS_KV for persistent storage.";
  }
  return null;
}
