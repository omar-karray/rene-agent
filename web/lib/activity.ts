/**
 * What happened since the PO last looked (René v2 P4, ADR-064), as the product's chat receives it: a run's end,
 * pushed by `GET /activity/stream` (server-sent events, one `notice` per run end of ingest, analyze or prioritize).
 * The chat shows it as a chip written by code; clicking it sends a ready-made question. René never starts a turn by
 * himself (D5): nothing is sent without the PO's click.
 */

/** What happened, and who did it (René v2 P4, ADR-064): one event of `activity_event`, as the console lists it. */
export type ActivityActor = "po" | "rene" | "pipeline" | "system";
export type ActivityEvent = {
  id: number;
  at: string;
  type: string;
  actor: ActivityActor;
  /** The signed-in person the gate passed (`Remote-User`), `local` without a gate; a run's events carry its launcher. */
  username: string;
  run_id: number | null;
  thread_id: string | null;
  /** Typed keys: « RUN-281 », « REQ-34 », « CAD-17 »… */
  refs: string[];
  /** Counts and details written by code. */
  data: Record<string, unknown>;
};

export const NOTICE_GRAPHS = ["ingest", "analyze", "prioritize"] as const;
export type NoticeGraph = (typeof NOTICE_GRAPHS)[number];
export const NOTICE_OUTCOMES = ["finished", "failed", "interrupted"] as const;
export type NoticeOutcome = (typeof NOTICE_OUTCOMES)[number];

export type RunNotice = {
  /** The event's id (`activity_event.id`): the stream's `Last-Event-ID`. */
  id: number;
  graph: NoticeGraph;
  outcome: NoticeOutcome;
  runId: number;
  /** « RUN-281 ». */
  ref: string;
  at: string;
};

/**
 * The run ends the product's chat tells (the owner, 2026-12-12: a run notice is the console's, not the chat's). Ingest
 * and the batch analysis are pipeline runs, started from the console's Pipeline page (or a schedule): the PO meets
 * their result as new feedback in Flux and in « Analyser les retours », whose steps the chat already tells; a chip
 * after each would be noise. A prioritize run is the PO's own act (Priorisation's « Relancer la priorisation »): the ranking they
 * read changed, so its chip stays and asks René what moved. The console keeps every run (Runs, Activity).
 */
export const CHAT_NOTICE_GRAPHS: readonly NoticeGraph[] = ["prioritize"];

/** Whether the chat shows this notice (`CHAT_NOTICE_GRAPHS`). */
export function toldInChat(notice: RunNotice): boolean {
  return CHAT_NOTICE_GRAPHS.includes(notice.graph);
}

/** Same origin: Traefik routes /api to the API. Without `after` the stream starts at the latest event (no backlog). */
export const ACTIVITY_STREAM_URL = "/api/activity/stream";

const isGraph = (v: unknown): v is NoticeGraph => NOTICE_GRAPHS.includes(v as NoticeGraph);
const OUTCOMES: Readonly<Record<string, NoticeOutcome>> = {
  "run.finished": "finished",
  "run.failed": "failed",
  "run.interrupted": "interrupted",
};

/** A `notice` event's data → the notice; anything else (another graph, a malformed line) → null. */
export function parseNotice(data: string): RunNotice | null {
  let raw: unknown;
  try {
    raw = JSON.parse(data);
  } catch {
    return null;
  }
  if (typeof raw !== "object" || raw === null) return null;
  const { id, type, graph, run_id, ref, at } = raw as Record<string, unknown>;
  const outcome = typeof type === "string" ? OUTCOMES[type] : undefined;
  if (typeof id !== "number" || typeof run_id !== "number" || !outcome || !isGraph(graph)) return null;
  return {
    id,
    graph,
    outcome,
    runId: run_id,
    ref: typeof ref === "string" ? ref : `RUN-${run_id}`,
    at: typeof at === "string" ? at : "",
  };
}
