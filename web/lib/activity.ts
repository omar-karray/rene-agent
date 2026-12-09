/**
 * What happened since the PO last looked (René v2 P4, ADR-064), as the product's chat receives it: a run's end,
 * pushed by `GET /activity/stream` (server-sent events, one `notice` per run end of ingest, analyze or prioritize).
 * The chat shows it as a chip written by code; clicking it sends a ready-made question. René never starts a turn by
 * himself (D5): nothing is sent without the PO's click.
 */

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
