import type { ContentPlan, Env, PlanStatus } from "./types";

const PLAN_PREFIX = "plan:";
const PLAN_INDEX_KEY = "plans:index";
const memory = new Map<string, ContentPlan>();
let memoryIndex: string[] = [];

function nowIso() { return new Date().toISOString(); }
function makePlanId() { return `plan_${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`; }

function normalizeStatus(value: unknown): PlanStatus {
  const s = String(value || "draft").toLowerCase();
  if (s === "draft" || s === "generated" || s === "committed" || s === "failed") return s;
  return "draft";
}

function asPlan(input: Partial<ContentPlan>): ContentPlan {
  const now = nowIso();
  return {
    id: typeof input.id === "string" && input.id ? input.id : makePlanId(),
    status: normalizeStatus(input.status),
    created_at: typeof input.created_at === "string" ? input.created_at : now,
    updated_at: typeof input.updated_at === "string" ? input.updated_at : now,
    input: input.input && typeof input.input === "object" ? input.input as ContentPlan["input"] : { idea: "" },
    plan: input.plan && typeof input.plan === "object" ? input.plan as ContentPlan["plan"] : {},
    provider: input.provider && typeof input.provider === "object" ? input.provider : undefined,
    error: input.error == null ? null : String(input.error),
    github: input.github && typeof input.github === "object" ? input.github : undefined,
    metadata: input.metadata && typeof input.metadata === "object" ? input.metadata : undefined,
  };
}

async function readIndex(kv: KVNamespace): Promise<string[]> {
  const raw = await kv.get(PLAN_INDEX_KEY);
  if (!raw) return [];
  try { const parsed = JSON.parse(raw); return Array.isArray(parsed) ? parsed.filter((x): x is string => typeof x === "string") : []; } catch { return []; }
}
async function writeIndex(kv: KVNamespace, ids: string[]) { await kv.put(PLAN_INDEX_KEY, JSON.stringify(Array.from(new Set(ids)))); }

export interface PlanStore {
  create(input: Partial<ContentPlan>): Promise<ContentPlan>;
  list(): Promise<ContentPlan[]>;
  get(id: string): Promise<ContentPlan | null>;
  save(plan: ContentPlan): Promise<ContentPlan>;
}

class KvPlanStore implements PlanStore {
  constructor(private kv: KVNamespace) {}
  async create(input: Partial<ContentPlan>): Promise<ContentPlan> {
    const plan = asPlan({ ...input, created_at: nowIso(), updated_at: nowIso() });
    await this.kv.put(`${PLAN_PREFIX}${plan.id}`, JSON.stringify(plan));
    const index = await readIndex(this.kv);
    index.unshift(plan.id);
    await writeIndex(this.kv, index);
    return plan;
  }
  async list(): Promise<ContentPlan[]> {
    const index = await readIndex(this.kv);
    const plans: ContentPlan[] = [];
    for (const id of index) {
      const raw = await this.kv.get(`${PLAN_PREFIX}${id}`);
      if (!raw) continue;
      try { plans.push(asPlan(JSON.parse(raw))); } catch {}
    }
    plans.sort((a, b) => (a.created_at < b.created_at ? 1 : a.created_at > b.created_at ? -1 : 0));
    return plans;
  }
  async get(id: string): Promise<ContentPlan | null> {
    const raw = await this.kv.get(`${PLAN_PREFIX}${id}`);
    if (!raw) return null;
    try { return asPlan(JSON.parse(raw)); } catch { return null; }
  }
  async save(plan: ContentPlan): Promise<ContentPlan> {
    const next = { ...asPlan(plan), updated_at: nowIso() };
    await this.kv.put(`${PLAN_PREFIX}${next.id}`, JSON.stringify(next));
    const index = await readIndex(this.kv);
    if (!index.includes(next.id)) { index.unshift(next.id); await writeIndex(this.kv, index); }
    return next;
  }
}

class MemoryPlanStore implements PlanStore {
  async create(input: Partial<ContentPlan>): Promise<ContentPlan> {
    const plan = asPlan({ ...input, created_at: nowIso(), updated_at: nowIso() });
    memory.set(plan.id, plan);
    memoryIndex = [plan.id, ...memoryIndex.filter((id) => id !== plan.id)];
    return structuredClone(plan);
  }
  async list(): Promise<ContentPlan[]> {
    return memoryIndex.map((id) => memory.get(id)).filter((p): p is ContentPlan => Boolean(p)).map((p) => structuredClone(p))
      .sort((a, b) => (a.created_at < b.created_at ? 1 : a.created_at > b.created_at ? -1 : 0));
  }
  async get(id: string): Promise<ContentPlan | null> {
    const p = memory.get(id);
    return p ? structuredClone(p) : null;
  }
  async save(plan: ContentPlan): Promise<ContentPlan> {
    const next = { ...asPlan(plan), updated_at: nowIso() };
    memory.set(next.id, next);
    if (!memoryIndex.includes(next.id)) memoryIndex.unshift(next.id);
    return structuredClone(next);
  }
}

const memoryStore = new MemoryPlanStore();

export function getPlanStore(env: Env): { store: PlanStore; mode: "kv" | "memory" } {
  if (env.JOBS_KV) return { store: new KvPlanStore(env.JOBS_KV), mode: "kv" };
  return { store: memoryStore, mode: "memory" };
}
