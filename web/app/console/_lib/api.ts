/** Typed client for the console endpoints of copilot-api (same origin: Traefik routes /api to the API). */

export type Status = "ok" | "degraded" | "down" | "planned";
export type Layer = "edge" | "apps" | "data" | "integrations" | "ai";

export type Component = {
  id: string;
  name: string;
  layer: Layer;
  role: string;
  status: Status;
  latency_ms: number | null;
  version: string | null;
  url: string | null;
  details: Record<string, string>;
};

export type Overview = { components: Component[]; active_llm: string; counts: Record<Status, number> };

export type TaskStatus = "open" | "in_progress" | "done";
export type Task = { id: string; status: TaskStatus; horizon: string | null; text: string };
export type Counts = { done: number; in_progress: number; open: number; total: number };
export type Phase = { id: string; title: string; tasks: Task[]; counts: Counts };
export type TaskBoard = { phases: Phase[]; counts: Counts; next: Task[] };

export type JournalEntry = {
  date: string;
  task: string;
  who: string;
  done: string;
  verified: string;
  dead_ends: string;
};

export type DocName = "plan" | "architecture" | "decisions" | "dataset" | "plane" | "demo";
export type Doc = { name: DocName; path: string; markdown: string };

export type Decision = "ok" | "fix" | "reject";
export type Review = { decision: Decision; note: string; at: string };
export type Author = { name: string; email: string; role: string; persona: string | null; internal: boolean };
export type Item = {
  id: string;
  channel: "email" | "intake" | "comment" | "inapp";
  theme: string;
  theme_label: string;
  signal: number | null;
  kind: string;
  expected_outcome: string;
  flags: string[];
  account_id: string;
  account_name: string;
  industry: string;
  segment: string;
  plan: string;
  author: Author;
  days_ago: number;
  sentiment: number;
  urgency: number;
  words: [number, number];
  facts: string[];
  comment_on_title: string | null;
  subject: string | null;
  body: string;
  review: Review | null;
};
export type Progress = { total: number; reviewed: number; ok: number; fix: number; reject: number };
export type Dataset = { items: Item[]; progress: Progress };

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, { cache: "no-store", ...init });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body && typeof body.detail === "string" ? body.detail : `HTTP ${response.status}`;
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const api = {
  overview: () => request<Overview>("/system/overview"),
  setProvider: (provider: string) =>
    request<{ active: string }>("/llm/active", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider }),
    }),
  tasks: () => request<TaskBoard>("/console/tasks"),
  journal: () => request<JournalEntry[]>("/console/journal"),
  doc: (name: DocName) => request<Doc>(`/console/docs/${name}`),
  dataset: () => request<Dataset>("/console/dataset"),
  review: (id: string, decision: Decision | null, note: string) =>
    request<{ review: Review | null; progress: Progress }>(`/console/dataset/${id}/review`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, note }),
    }),
};
