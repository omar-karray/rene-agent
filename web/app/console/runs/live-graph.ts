/**
 * The live graph's state (TC.12), from the trace's events and a hand layout, and nothing else: which steps are
 * waiting, running, done or failed, which edges the run took and how often, where the run is now, and each step's
 * model calls. Pure functions, like `live-run.ts`: a tab opened late gets every event replayed from the first
 * (`useRunTrace`), so it draws the same picture.
 *
 * The trace does not name the edges a run takes (LangGraph decides them in its routing functions): they are read
 * from the order of the steps. A step that ends joins a frontier; the next step to start takes the layout's edge
 * from each frontier step that has one to it (four fetches → `normalize_messages`, all at once), and a run that ends
 * on `done` leaves through the frontier's exits. A loop is an edge taken more than once (`embed_feedback` →
 * `read_feedback`, once per chunk after the first).
 */
import { summarize, type Items, type StepState, type TraceEvent } from "@/lib/run-trace";
import { END, edgeKey, type GraphLayout, type LayoutEdge } from "./graph-layouts";
import { isCall, liveState, nodeStarts, pace, type Starts } from "./live-run";
import { duration, grouped, itemVerb, left } from "./run-format";

/** How a model call went: answered, answered on a retry of a refused answer, or not answered at all. */
export type CallTone = "ok" | "retry" | "failed";

export type NodeLive = {
  id: string;
  state: StepState;
  /** Summed over its runs. */
  seconds: number;
  /** Times it started (a step in a loop runs once per pass). */
  runs: number;
  calls: number;
  retries: number;
  failedCalls: number;
  /** Its newest model call: `key` changes with each call, so the drawing can replay its pulse. */
  lastCall: { key: number; tone: CallTone } | null;
  items: Items | null;
  /** The error a run of it ended with (its exception's name). */
  error: string | null;
};

export type EdgeLive = { taken: number };

export type GraphLive = {
  nodes: Record<string, NodeLive>;
  edges: Record<string, EdgeLive>;
  /** The edge the run took last, while the step it leads to runs: drawn moving. */
  current: string | null;
  /** Where the run is: a step, or an exit edge's key once the run ended through it; null before the first step. */
  token: { node: string } | { exit: string } | null;
  end: "done" | "error" | null;
  starts: Starts;
};

export function callTone(call: { ok: boolean; retry?: boolean }): CallTone {
  if (!call.ok) return "failed";
  return call.retry ? "retry" : "ok";
}

/** The edges taken, in the order of the steps (see the module's note). */
function traverse(events: readonly TraceEvent[], layout: GraphLayout) {
  const known = new Set(layout.edges.map((e) => edgeKey(e.from, e.to)));
  const taken: Record<string, number> = {};
  const take = (key: string) => (taken[key] = (taken[key] ?? 0) + 1);
  let frontier: string[] = [];
  let last: { key: string; to: string } | null = null;
  let exit: string | null = null;
  const open = new Map<string, number>();
  let current: string | null = null; // the most recently started step
  let failed: string | null = null; // the step whose run raised, if one did
  for (const e of events) {
    if (e.type === "node_start") {
      const from = frontier.filter((f) => known.has(edgeKey(f, e.node)));
      from.forEach((f) => take(edgeKey(f, e.node)));
      if (from.length > 0) last = { key: edgeKey(from[from.length - 1], e.node), to: e.node };
      frontier = frontier.filter((f) => !from.includes(f));
      open.set(e.node, (open.get(e.node) ?? 0) + 1);
      current = e.node;
    } else if (e.type === "node_end") {
      open.set(e.node, Math.max(0, (open.get(e.node) ?? 0) - 1));
      if (e.error) failed = e.node;
      else if (!frontier.includes(e.node)) frontier.push(e.node);
    } else if (e.type === "done") {
      for (const f of frontier) {
        const key = edgeKey(f, END);
        if (known.has(key)) {
          take(key);
          exit = key;
        }
      }
    }
  }
  const running = [...open.entries()].filter(([, n]) => n > 0).map(([node]) => node);
  return { taken, last, exit, running, current, failed, frontier };
}

export function liveGraph(events: readonly TraceEvent[], layout: GraphLayout): GraphLive {
  const summary = summarize(
    events,
    layout.nodes.map((n) => ({ id: n.id, nodes: [n.id] })),
  );
  const nodes: Record<string, NodeLive> = {};
  summary.steps.forEach((step) => {
    nodes[step.id] = {
      id: step.id,
      state: liveState(step, summary),
      seconds: step.seconds,
      runs: 0,
      calls: step.calls,
      retries: 0,
      failedCalls: 0,
      lastCall: null,
      items: step.items,
      error: null,
    };
  });
  events.forEach((e, index) => {
    const node = "node" in e ? nodes[e.node] : undefined;
    if (!node) return;
    if (e.type === "node_start") node.runs += 1;
    if (e.type === "node_end" && e.error) node.error = e.error;
    if (isCall(e)) {
      const tone = callTone(e);
      if (tone === "retry") node.retries += 1;
      if (tone === "failed") node.failedCalls += 1;
      node.lastCall = { key: e.seq ?? -index, tone };
    }
  });

  const { taken, last, exit, running, current, failed, frontier } = traverse(events, layout);
  const edges: Record<string, EdgeLive> = {};
  for (const e of layout.edges) edges[edgeKey(e.from, e.to)] = { taken: taken[edgeKey(e.from, e.to)] ?? 0 };

  const end = summary.end?.type ?? null;
  const lastLive = last !== null && end === null && running.includes(last.to) ? last.key : null;
  // The run is on the step that failed, if one did; else on its newest open step; between two steps, on the one that
  // just ended; once done, on its way out through the exit it took.
  const open = current !== null && running.includes(current) ? current : running.at(-1);
  const here = failed ?? open ?? frontier.at(-1) ?? current;
  const token: GraphLive["token"] = end === "done" && exit ? { exit } : here ? { node: here } : null;
  return { nodes, edges, current: lastLive, token, end, starts: nodeStarts(events) };
}

// ── words ───────────────────────────────────────────────────────────────────────────────────────────

/** A piece of a line, with the meaning its colour carries. */
export type Words = { text: string; tone?: "model" | "warn" | "bad" | "ok" | "strong" };

const STATE_WORDS: Record<StepState, string> = {
  waiting: "waiting",
  running: "running",
  done: "done",
  failed: "failed",
  skipped: "not reached",
};

/** A running step's time, whole seconds: « 34 s », « 2 min 5 s ». */
const sinceWords = (seconds: number): string => (seconds < 60 ? `${Math.floor(seconds)} s` : duration(Math.floor(seconds)));

/** « 364 calls · 2 retries · 1 failed », coloured by meaning; empty for a step without calls. */
export function callWords(node: NodeLive): Words[] {
  if (node.calls === 0) return [];
  const words: Words[] = [{ text: `${grouped(node.calls)} ${node.calls === 1 ? "call" : "calls"}`, tone: "model" }];
  if (node.retries > 0) words.push({ text: ` · ${grouped(node.retries)} ${node.retries === 1 ? "retry" : "retries"}`, tone: "warn" });
  if (node.failedCalls > 0) words.push({ text: ` · ${grouped(node.failedCalls)} failed`, tone: "bad" });
  return words;
}

/**
 * The two short lines under a step. `itemsElsewhere`: the step is in a loop that tells its items and passes (the
 * loop's label), so the step itself says its time only.
 */
export function nodeLines(node: NodeLive, live: GraphLive, now: number, itemsElsewhere: boolean): Words[][] {
  const calls = callWords(node);
  const passes = node.runs > 1 && !itemsElsewhere ? `${node.runs} passes · ` : "";
  switch (node.state) {
    case "waiting":
      return [];
    case "skipped":
      return [[{ text: STATE_WORDS.skipped }]];
    case "failed":
      return [[{ text: `failed${node.error ? ` · ${node.error}` : ""} · ${duration(node.seconds)}`, tone: "bad" }], calls];
    case "done":
      return [[{ text: "✓ ", tone: "ok" }, { text: `${passes}${duration(node.seconds)}` }], calls];
    case "running": {
      const { items } = node;
      if (items && items.total > 0 && !itemsElsewhere) {
        const speed = pace(items, live.starts.get(node.id)?.first, now);
        return [
          [{ text: `${grouped(items.done)} / ${grouped(items.total)}`, tone: "strong" }, ...(speed ? [{ text: ` · ${left(speed.secondsLeft)}` }] : [])],
          calls,
        ];
      }
      const since = live.starts.get(node.id)?.last;
      return [[{ text: since === undefined ? "running" : sinceWords(Math.max(0, now - since)) }], calls];
    }
  }
}

/** A loop's words: « reading 125 / 361 » then « 12.3 / min · ~19 min left », or « 361 / 361 · 15 passes » once done.
 * The items are the step's of the loop that works through them (`ITEM_STEPS`); null when it has none yet. */
export function loopLines(edge: LayoutEdge, live: GraphLive, now: number): Words[][] | null {
  const node = [live.nodes[edge.to], live.nodes[edge.from]].find((n) => n?.items);
  const items = node?.items;
  if (!node || !items) return null;
  const passes = node.runs;
  if (node.state !== "running") {
    return [[{ text: `${grouped(items.done)} / ${grouped(items.total)}`, tone: "strong" }, { text: ` · ${passes} ${passes === 1 ? "pass" : "passes"}` }]];
  }
  const speed = pace(items, live.starts.get(node.id)?.first, now);
  return [
    [{ text: `${itemVerb(node.id)} ` }, { text: `${grouped(items.done)} / ${grouped(items.total)}`, tone: "strong" }],
    speed ? [{ text: `${speed.perMinute.toFixed(1)} / min · ${left(speed.secondsLeft)}` }] : [{ text: `pass ${passes}` }],
  ];
}

/** What a step's tooltip and accessible name say: every number of it, in one line. */
export function nodeSummary(node: NodeLive, model: boolean): string {
  const parts = [node.id, model ? "calls the model" : "code", STATE_WORDS[node.state]];
  if (node.runs > 1) parts.push(`${node.runs} passes`);
  if (node.state !== "waiting" && node.state !== "skipped") parts.push(duration(node.seconds));
  if (node.items) parts.push(`${grouped(node.items.done)} of ${grouped(node.items.total)}`);
  parts.push(...callWords(node).map((w) => w.text.replace(/^ · /, "")));
  if (node.error) parts.push(`error ${node.error}`);
  return parts.join(" · ");
}
