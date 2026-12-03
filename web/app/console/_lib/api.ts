/** Typed client for the console endpoints of copilot-api (same origin: Traefik routes /api to the API). */
import { ApiError, request } from "@/lib/api";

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

export type DocName = "plan" | "architecture" | "decisions" | "dataset" | "plane" | "demo" | "evals";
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

export type GraphEdge = { source: string; target: string; conditional: boolean };
export type GraphView = { name: string; summary: string; nodes: string[]; edges: GraphEdge[]; mermaid: string };
/** One node of a run, from the step recorder (TC.3). Runs recorded before TC.3 have no `steps`. */
export type StepStats = { node: string; runs: number; seconds: number; llm_calls: number; errors: number };
export type RunView = {
  id: number;
  graph: string;
  provider: string | null;
  model: string | null;
  started_at: string;
  finished_at: string | null;
  seconds: number | null;
  stats: Record<string, unknown> & { steps?: StepStats[] };
};
export type ThemeView = { id: number; label: string; summary: string; size: number };
export type DataView = {
  feedback: number;
  processed: number;
  embedded: number;
  flagged: number;
  by_channel: Record<string, number>;
  by_kind: Record<string, number>;
  in_themes: number;
  themes: ThemeView[];
};

/** One model call of a run, as the provider received it and as it answered (TC.4). */
export type CallView = {
  id: number;
  seq: number;
  node: string;
  model: string | null;
  system_sha: string | null;
  messages: { role: string; content: string }[];
  response: string | null;
  error: string | null;
  input_tokens: number | null;
  output_tokens: number | null;
  seconds: number;
};
export type CallsPage = { total: number; calls: CallView[] };
export type PromptView = { sha: string; text: string };

/** Live trace events of a run (TT.8, `GET /runs/{id}/trace`): names and numbers only. */
export type TraceEvent =
  | { type: "run"; at: number; run_id: number; graph: string; model: string }
  | { type: "node_start"; at: number; node: string }
  | { type: "node_end"; at: number; node: string; seconds: number; counts?: Record<string, number>; error?: string }
  | { type: "llm_call"; at: number; node: string; seconds: number; ok: boolean }
  | { type: "done"; at: number; report: Record<string, unknown> }
  | { type: "error"; at: number; detail: string };
export const TRACE_EVENTS = ["run", "node_start", "node_end", "llm_call", "done", "error"] as const;

export type ChatTurn = { role: "user" | "assistant"; content: string };
export type PlaygroundDone = {
  provider: string;
  model: string;
  first_token_ms: number | null;
  seconds: number;
  chars: number;
};
export type PlaygroundEvent =
  | { event: "token"; data: { text: string } }
  | { event: "done"; data: PlaygroundDone }
  | { event: "error"; data: { detail: string } };

/** Splits a server-sent-events buffer into complete events and the unfinished rest. */
export function parseEvents(buffer: string): { events: PlaygroundEvent[]; rest: string } {
  const blocks = buffer.split("\n\n");
  const rest = blocks.pop() ?? "";
  const events = blocks.flatMap((block) => {
    const name = /^event: (.+)$/m.exec(block)?.[1];
    const data = /^data: (.+)$/m.exec(block)?.[1];
    return name && data ? [{ event: name, data: JSON.parse(data) } as PlaygroundEvent] : [];
  });
  return { events, rest };
}

/**
 * POST /llm/playground and hand each event to `onEvent` as it arrives. A refusal before streaming (409: replay or a
 * locked cloud model; 422: invalid turns) throws like `request()` does.
 */
export async function streamPlayground(
  body: { system: string; messages: ChatTurn[] },
  onEvent: (event: PlaygroundEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const response = await fetch("/api/llm/playground", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok || !response.body) {
    const detail: unknown = await response.json().catch(() => undefined);
    const message =
      typeof detail === "object" && detail !== null && "detail" in detail && typeof detail.detail === "string"
        ? detail.detail
        : `HTTP ${response.status}`;
    throw new ApiError(response.status, message);
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    const parsed = parseEvents(buffer + value);
    buffer = parsed.rest;
    parsed.events.forEach(onEvent);
  }
}

export type IngestChannel = "email" | "intake" | "comment" | "inapp";
export type ChannelStats = {
  fetched: number;
  new: number;
  skipped: number;
  failed: number;
  archived: number;
  error: string | null;
};
/** What `POST /ingest/run` answers once the run is over (a few seconds, no model call). */
export type IngestReport = {
  run_id: number;
  channels: Record<IngestChannel, ChannelStats>;
  total: ChannelStats;
  seconds: number;
};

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
  graphs: () => request<GraphView[]>("/console/graphs"),
  runs: (limit = 30) => request<RunView[]>(`/console/runs?limit=${limit}`),
  data: () => request<DataView>("/console/data"),
  calls: (runId: number, node: string, offset: number, limit: number) =>
    request<CallsPage>(`/console/runs/${runId}/calls?node=${encodeURIComponent(node)}&offset=${offset}&limit=${limit}`),
  prompt: (sha: string) => request<PromptView>(`/console/prompts/${sha}`),
  startIngest: () => request<IngestReport>("/ingest/run", { method: "POST" }),
  startAnalysis: () => request<{ run_id: number }>("/analysis/run", { method: "POST" }),
  review: (id: string, decision: Decision | null, note: string) =>
    request<{ review: Review | null; progress: Progress }>(`/console/dataset/${id}/review`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, note }),
    }),
};
