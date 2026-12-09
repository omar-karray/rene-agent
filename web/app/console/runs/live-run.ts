/**
 * The live run view's numbers (TC.10), counted from the trace's events and nothing else (hard rule 1: code counts).
 * Pure functions: a tab opened late gets every event replayed from the first (`useRunTrace`), so it shows the same.
 */
import type { Items, RunSummary, StepState, StepView, TraceEvent } from "@/lib/run-trace";

export type CallEvent = Extract<TraceEvent, { type: "llm_call" }>;

export type CallTotals = {
  calls: number;
  /** The provider failed to answer (network, timeout, HTTP error): not a refused answer, which is a retry. */
  failed: number;
  retries: number;
  inputTokens: number;
  outputTokens: number;
  /** Calls without a usage report (failed, or a provider that sends none): left out of the token sums. */
  unreported: number;
  meanSeconds: number | null;
};

export const isCall = (e: TraceEvent): e is CallEvent => e.type === "llm_call";

export function callTotals(events: readonly TraceEvent[]): CallTotals {
  const calls = events.filter(isCall);
  const reported = calls.filter((c) => typeof c.input_tokens === "number" && typeof c.output_tokens === "number");
  const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);
  return {
    calls: calls.length,
    failed: calls.filter((c) => !c.ok).length,
    retries: calls.filter((c) => c.retry === true).length,
    inputTokens: sum(reported.map((c) => c.input_tokens ?? 0)),
    outputTokens: sum(reported.map((c) => c.output_tokens ?? 0)),
    unreported: calls.length - reported.length,
    meanSeconds: calls.length > 0 ? sum(calls.map((c) => c.seconds)) / calls.length : null,
  };
}

/** The run's model: its `run` event's, else the last call's; null for a run without one (ingest, seed, reset). */
export function runModel(events: readonly TraceEvent[]): string | null {
  const first = events[0];
  if (first?.type === "run" && first.model) return first.model;
  return events.filter(isCall).findLast((c) => c.model)?.model ?? null;
}

/** When each node first and last started, on the run's clock (`at`): a step's pace and a running step's time. */
export type Starts = Map<string, { first: number; last: number }>;

export function nodeStarts(events: readonly TraceEvent[]): Starts {
  const starts: Starts = new Map();
  for (const e of events) {
    if (e.type !== "node_start") continue;
    const known = starts.get(e.node);
    starts.set(e.node, { first: known?.first ?? e.at, last: e.at });
  }
  return starts;
}

/** Items per minute since the step first started, and the time left at that pace; null before the first item. */
export type Pace = { perMinute: number; secondsLeft: number };

export function pace(items: Items, startedAt: number | undefined, now: number): Pace | null {
  const spent = startedAt === undefined ? 0 : now - startedAt;
  if (items.done <= 0 || spent <= 0) return null;
  const perSecond = items.done / spent;
  return { perMinute: perSecond * 60, secondsLeft: (items.total - items.done) / perSecond };
}

/**
 * A step's state for the live view: one that works through items stays running until its last item, while the run
 * goes on. analyze's `read_feedback` ends after each chunk and starts again after `embed_feedback`: without this, it
 * would flicker between running and done every chunk.
 */
export function liveState(step: StepView, summary: RunSummary): StepState {
  const { items } = step;
  const unfinished = items !== null && items.done < items.total;
  return unfinished && summary.end === null && step.state === "done" ? "running" : step.state;
}
