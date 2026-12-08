/**
 * The live trace of a graph run (`GET /runs/{id}/trace`, api/app/graphs/trace.py), shared by the developer console
 * and the product screens: one hook follows a run, one pure function turns its events into steps and progress.
 * The trace holds names and numbers only, never customer text: what the screens show is built from those.
 */
import { useEffect, useRef, useState } from "react";

export type TraceEvent =
  | { type: "run"; at: number; run_id: number; graph: string; model?: string } // ingest has no model
  | { type: "node_start"; at: number; node: string }
  | { type: "node_end"; at: number; node: string; seconds: number; counts?: Record<string, number>; error?: string }
  | {
      type: "llm_call";
      at: number;
      node: string;
      seconds: number;
      ok: boolean;
      // Since TC.10 (absent from an older API): the call's number in the call log, its model, the tokens the provider
      // reported (null: none reported, or the call failed), and whether it retried a refused structured answer.
      seq?: number;
      model?: string | null;
      input_tokens?: number | null;
      output_tokens?: number | null;
      retry?: boolean;
    }
  | { type: "done"; at: number; report: Record<string, unknown> }
  | { type: "error"; at: number; detail: string };
export type TraceEnd = Extract<TraceEvent, { type: "done" | "error" }>;
export const TRACE_EVENTS = ["run", "node_start", "node_end", "llm_call", "done", "error"] as const;

// ── Summary ─────────────────────────────────────────────────────────────────────────────────────────

/** A step as a screen names it, and the graph nodes it covers (the console: one node each). */
export type StepDef = { id: string; nodes: readonly string[] };
/** `skipped`: the run ended without reaching the step (analyze with nothing new stops after its first node). */
export type StepState = "waiting" | "running" | "done" | "failed" | "skipped";
export type Items = { done: number; total: number };
export type StepView = { id: string; state: StepState; seconds: number; calls: number; items: Items | null };
export type RunSummary = {
  graph: string | null;
  steps: StepView[];
  /** Over the steps that work through items; null when no total is known yet (or the graph has none: ingest). */
  progress: Items | null;
  calls: number;
  failedCalls: number;
  end: TraceEnd | null;
};

/**
 * Steps that work through a list of items, with where their total comes from: an earlier node's `counts`. `done`
 * counts items from a node's `counts` too, summed over its runs; without it, the step's model calls count, capped at
 * the total (one call per item, two when an answer is retried: the count may reach the total a little early, the ✓
 * is the truth). Mirrors api/app/analysis/graphs/read_feedback.py, ground_needs.py (needs, counted where the loop starts
 * again: `retrieve_sections`), plan_requests.py (`group_new_needs` → `clusters`: one call per group), group_themes.py
 * (`group_new_themes` → `new_themes`: one call per new theme) and prioritize.py
 * (`select_evidence` → `shown`, `score_rice` → `scores`: every scored request gets a MoSCoW proposal and, once ranked, a
 * rationale).
 */
type Count = readonly [node: string, key: string];
type ItemSpec = { total: Count; done?: Count };
export const ITEM_STEPS: Record<string, Record<string, ItemSpec>> = {
  analyze: {
    read_feedback: { total: ["load_unread_feedback", "pending"], done: ["save_readings", "extracted"] },
    retrieve_sections: { total: ["load_ungrounded_needs", "ungrounded"], done: ["save_groundings", "grounded"] },
    write_requests: { total: ["group_new_needs", "clusters"] },
    name_themes: { total: ["group_new_themes", "new_themes"] },
  },
  prioritize: {
    assess_impact: { total: ["select_evidence", "shown"] },
    propose_moscow: { total: ["score_rice", "scores"] },
    explain_ranks: { total: ["score_rice", "scores"] },
  },
};

/**
 * The PO's steps of the two runs the Analyse page follows (TT.8, TS.4), over the graphs' nodes: ingest (api/app/graphs/
 * ingest.py, no model) and analyze (api/app/analysis/graphs/pipeline.py), in the run's order: read, check each need
 * against the product's documentation (ADR-059), write the requests, match them to the backlog, group them into themes.
 * `read` holds `read_feedback`, so it shows « 7/12 ».
 */
export const INGEST_STEPS = [
  {
    id: "collect",
    nodes: [
      "fetch_mailpit",
      "fetch_plane_intake",
      "fetch_plane_comments",
      "fetch_storage_drops",
      "normalize_messages",
      "drop_duplicates",
      "save_feedback",
      "attribute_relayed",
      "archive_payloads",
    ],
  },
] as const;
export const ANALYZE_STEPS = [
  { id: "read", nodes: ["load_unread_feedback", "read_feedback", "check_readings", "embed_needs", "save_readings"] },
  { id: "ground", nodes: ["load_ungrounded_needs", "retrieve_sections", "judge_needs", "save_groundings"] },
  { id: "write", nodes: ["load_open_needs", "attach_to_requests", "group_new_needs", "write_requests"] },
  { id: "match", nodes: ["match_to_backlog", "save_requests"] },
  {
    id: "themes",
    nodes: ["load_unthemed_requests", "assign_to_themes", "group_new_themes", "name_themes", "save_themes"],
  },
] as const;
export type AnalyzeStep = (typeof ANALYZE_STEPS)[number]["id"];

type NodeTally = {
  started: number;
  ended: number;
  seconds: number;
  calls: number;
  failed: boolean;
  last: Record<string, number>;
  sum: Record<string, number>;
};

function tally(events: readonly TraceEvent[]) {
  const nodes = new Map<string, NodeTally>();
  const node = (name: string) => {
    const found = nodes.get(name) ?? { started: 0, ended: 0, seconds: 0, calls: 0, failed: false, last: {}, sum: {} };
    nodes.set(name, found);
    return found;
  };
  let graph: string | null = null;
  let calls = 0;
  let failedCalls = 0;
  for (const e of events) {
    if (e.type === "run") graph = e.graph;
    if (e.type === "node_start") node(e.node).started += 1;
    if (e.type === "node_end") {
      const n = node(e.node);
      n.ended += 1;
      n.seconds += e.seconds;
      n.failed ||= e.error !== undefined;
      for (const [key, value] of Object.entries(e.counts ?? {})) {
        n.last[key] = value;
        n.sum[key] = (n.sum[key] ?? 0) + value;
      }
    }
    if (e.type === "llm_call") {
      node(e.node).calls += 1;
      calls += 1;
      if (!e.ok) failedCalls += 1;
    }
  }
  const last = events.at(-1);
  const end = last?.type === "done" || last?.type === "error" ? last : null;
  return { nodes, graph, calls, failedCalls, end };
}

/** Everything a progress view shows, from the events so far. `steps` omitted: one step per node, in order seen. */
export function summarize(events: readonly TraceEvent[], steps?: readonly StepDef[]): RunSummary {
  const { nodes, graph, calls, failedCalls, end } = tally(events);
  const specs = ITEM_STEPS[graph ?? ""] ?? {};
  const defs = steps ?? [...nodes.keys()].map((n) => ({ id: n, nodes: [n] }));

  const itemsOf = (name: string, spec: ItemSpec): Items | null => {
    const total = nodes.get(spec.total[0])?.last[spec.total[1]];
    if (total === undefined) return null;
    const n = nodes.get(name);
    const finished = n !== undefined && !n.failed && n.ended > 0 && n.ended >= n.started;
    const done = spec.done
      ? (nodes.get(spec.done[0])?.sum[spec.done[1]] ?? 0)
      : finished
        ? total
        : Math.min(n?.calls ?? 0, total);
    return { done: Math.min(done, total), total };
  };

  const views = defs.map((def): StepView => {
    const own = def.nodes.flatMap((name) => nodes.get(name) ?? []);
    const started = own.some((n) => n.started > 0);
    const open = own.some((n) => n.started > n.ended);
    const allEnded = own.length === def.nodes.length && own.every((n) => n.ended > 0 && !(n.started > n.ended));
    const state: StepState = own.some((n) => n.failed)
      ? "failed"
      : !started
        ? end
          ? "skipped"
          : "waiting"
        : end
          ? end.type === "error" && open
            ? "failed"
            : "done"
          : open || !allEnded
            ? "running"
            : "done";
    const counted = def.nodes.filter((name) => specs[name]).map((name) => itemsOf(name, specs[name]));
    const known = counted.filter((c): c is Items => c !== null);
    const items =
      known.length === 0 || known.length < counted.length
        ? null
        : known.reduce<Items>((a, c) => ({ done: a.done + c.done, total: a.total + c.total }), { done: 0, total: 0 });
    return {
      id: def.id,
      state,
      seconds: own.reduce((s, n) => s + n.seconds, 0),
      calls: own.reduce((s, n) => s + n.calls, 0),
      items,
    };
  });

  return { graph, steps: views, progress: overall(graph, specs, itemsOf), calls, failedCalls, end };
}

/** All item steps together; a total not known yet is taken as the largest known one (prioritize's later steps
 * work through at most as many requests as the first), so the bar does not jump back when it becomes known. */
function overall(
  graph: string | null,
  specs: Record<string, ItemSpec>,
  itemsOf: (name: string, spec: ItemSpec) => Items | null,
): Items | null {
  if (graph === null) return null;
  const all = Object.entries(specs).map(([name, spec]) => itemsOf(name, spec));
  const known = all.filter((i): i is Items => i !== null);
  if (known.length === 0) return null;
  const guess = Math.max(...known.map((i) => i.total));
  return all.reduce<Items>(
    (a, i) => ({ done: a.done + (i?.done ?? 0), total: a.total + (i?.total ?? guess) }),
    { done: 0, total: 0 },
  );
}

// ── Following a run ─────────────────────────────────────────────────────────────────────────────────

export type RunTrace = {
  events: TraceEvent[];
  /** Seconds since the run started: ticks every second while it runs, fixed at its end. */
  elapsed: number;
  /** The trace cannot be read (404: the API restarted, or the run is too old to be live). */
  lost: boolean;
};

type Received = { runId: number | null; events: TraceEvent[]; origin: number | null; lost: boolean };
const NOTHING: Received = { runId: null, events: [], origin: null, lost: false };

/**
 * Follows one run's trace until `done` or `error`, then closes (EventSource would otherwise reconnect) and calls
 * `onEnd` with that last event. The server replays every event from the first to a late subscriber, so a page reloaded mid-run catches
 * up; for the same reason a reconnect after a network blip starts the list again at its `run` event.
 */
export function useRunTrace(runId: number | null, onEnd?: (runId: number, end: TraceEnd) => void): RunTrace {
  // Events are kept with the run they belong to: a new run starts from an empty list, no reset needed.
  const [received, setReceived] = useState<Received>(NOTHING);
  const onEndRef = useRef(onEnd);
  useEffect(() => {
    onEndRef.current = onEnd;
  });

  useEffect(() => {
    if (runId === null) return;
    const source = new EventSource(`/api/runs/${runId}/trace`);
    const receive = (message: Event) => {
      if (!(message instanceof MessageEvent) || typeof message.data !== "string") {
        // The connection itself failed. CLOSED: refused for good (404); otherwise the browser retries.
        if (source.readyState === EventSource.CLOSED) setReceived((r) => ({ ...current(r, runId), lost: true }));
        return;
      }
      const event = JSON.parse(message.data) as TraceEvent;
      // The run's clock origin, from the freshest event: replayed old events arrive late and would push it back.
      const origin = Date.now() - event.at * 1000;
      setReceived((r) => {
        const mine = current(r, runId);
        const events = event.type === "run" ? [event] : [...mine.events, event];
        return { runId, events, origin: Math.min(mine.origin ?? origin, origin), lost: false };
      });
      if (event.type === "done" || event.type === "error") {
        source.close();
        onEndRef.current?.(runId, event);
      }
    };
    TRACE_EVENTS.forEach((type) => source.addEventListener(type, receive));
    return () => source.close();
  }, [runId]);

  const mine = received.runId === runId ? received : NOTHING;
  const last = mine.events.at(-1);
  const ended = last?.type === "done" || last?.type === "error" || mine.lost;
  const elapsed = useElapsed(mine.origin, ended ? null : runId, last?.at ?? 0);
  return { events: mine.events, elapsed, lost: mine.lost };
}

function current(r: Received, runId: number): Received {
  return r.runId === runId ? r : { ...NOTHING, runId };
}

/**
 * Wall-clock seconds since `origin`, re-rendered every second while `ticking` is set; never below `floor` (the last
 * event's time). The clock is read in the timer only, never while rendering: Next.js prerenders the page, and a time
 * read then would be frozen into the HTML.
 */
function useElapsed(origin: number | null, ticking: number | null, floor: number): number {
  const [now, setNow] = useState<number | null>(null);
  useEffect(() => {
    if (ticking === null) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [ticking]);
  if (origin === null || ticking === null || now === null) return floor;
  return Math.max(floor, (now - origin) / 1000);
}
