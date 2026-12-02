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
  ENVIRONMENT?: string;
  CORS_ORIGIN?: string;
  GITHUB_TOKEN?: string;
  GITHUB_WEBHOOK_SECRET?: string;
  GITHUB_REPO?: string;
  GITHUB_WORKFLOW?: string;
  API_AUTH_TOKEN?: string;
}

export interface JobStore {
  create(input: Partial<JobRecord> & { type?: string; payload?: Record<string, unknown> }): Promise<JobRecord>;
  list(): Promise<JobRecord[]>;
  get(id: string): Promise<JobRecord | null>;
  save(job: JobRecord): Promise<JobRecord>;
}
