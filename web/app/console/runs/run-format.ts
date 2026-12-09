/** How the Runs page words a run: one line of what it did, a duration, an age. Pure functions, English. */
import type { RunView } from "../_lib/api";

type Stats = Record<string, unknown>;
const num = (stats: Stats, key: string): number | undefined =>
  typeof stats[key] === "number" ? (stats[key] as number) : undefined;

/** One line per run, from the stats each run records (seed: per target; ingest: per channel; analyze: per phase). */
export function highlights(run: RunView): string {
  const s = run.stats;
  if (typeof s.error === "string") return `failed: ${s.error}`;
  if (run.graph === "seed") {
    const failed = Array.isArray(s.failed) ? s.failed : [];
    const line = `${num(s, "created") ?? 0} created, ${num(s, "kept") ?? 0} already there`;
    return failed.length > 0 ? `${line}, failed: ${failed.join(", ")}` : line;
  }
  if (run.graph === "ingest") {
    const total = (s.total ?? {}) as Stats;
    return `${num(total, "new") ?? 0} new, ${num(total, "skipped") ?? 0} already stored, ${num(total, "failed") ?? 0} failed`;
  }
  if (run.graph === "analyze") {
    const themes = Array.isArray(s.themes) ? s.themes.length : 0;
    const parts = [
      `${num(s, "extracted") ?? 0}/${num(s, "pending") ?? 0} read`,
      `${num(s, "clusters") ?? 0} groups`,
      `${themes} new themes`,
    ];
    if (s.stopped) parts.push("stopped: model unreachable");
    return parts.join(", ");
  }
  if (run.graph === "reset") {
    const cleared = (s.cleared ?? {}) as Stats;
    const plane = Array.isArray(s.plane_deleted) ? s.plane_deleted.length : 0;
    const parts = [`from ${typeof s.scope === "string" ? s.scope : "?"}`, `${num(cleared, "themes") ?? 0} themes`];
    parts.push(`${num(cleared, "requests") ?? 0} requests`, `${plane} Plane items cleared`);
    if (num(cleared, "readings") !== undefined) parts.push(`${num(cleared, "readings")} readings`);
    return parts.join(", ");
  }
  if (run.graph === "knowledge") {
    const parts = [`${num(s, "chunks") ?? 0} sections`, `+${num(s, "added") ?? 0}`, `~${num(s, "updated") ?? 0}`];
    parts.push(`−${num(s, "removed") ?? 0}`, `${num(s, "embedded") ?? 0} embedded`);
    return parts.join(", ");
  }
  if (run.graph === "prioritize") {
    // The keys of the run's summary (`prioritization/views.py` RunSummary): judged now, judgment reused, failed.
    const parts = [`${num(s, "judged") ?? 0} judged`, `${num(s, "reused") ?? 0} reused`];
    if (num(s, "failed")) parts.push(`${num(s, "failed")} failed`);
    if (num(s, "unscored")) parts.push(`${num(s, "unscored")} not ranked`);
    if (s.stopped) parts.push("stopped: model unreachable");
    return parts.join(", ");
  }
  return "";
}

export function duration(seconds: number | null): string {
  if (seconds === null) return "running?";
  if (seconds < 60) return `${seconds.toFixed(1)} s`;
  return `${Math.floor(seconds / 60)} min ${Math.round(seconds % 60)} s`;
}

/** « 3 min ago », against `now` (a query's `dataUpdatedAt`: the clock is never read while rendering). */
export function ago(iso: string, now: number): string {
  const seconds = Math.max(0, (now - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86_400) return `${Math.floor(seconds / 3600)} h ago`;
  return `${Math.floor(seconds / 86_400)} d ago`;
}

/**
 * done · failed · running (no `finished_at`: still running, or its process died mid-run). A seed that could not reach
 * one of its targets counts as failed: it ended, but the tools are not all filled.
 */
export type RunState = "done" | "failed" | "running";
export function runState(run: RunView): RunState {
  if (run.finished_at === null) return "running";
  const { error, failed } = run.stats;
  const seedFailed = run.graph === "seed" && Array.isArray(failed) && failed.length > 0;
  return typeof error === "string" || seedFailed ? "failed" : "done";
}

// ── the live run view (TC.10) ───────────────────────────────────────────────────────────────────────

/** What René is doing, by run (seed and knowledge are not his graphs: read as work done for him). */
const ACTIVITY: Record<string, string> = {
  seed: "seeding",
  ingest: "ingesting",
  reset: "resetting",
  analyze: "analysing",
  prioritize: "prioritizing",
  knowledge: "indexing knowledge",
};

export function activity(graph: string | null, end: "done" | "error" | null): string {
  if (end === "done") return "finished";
  if (end === "error") return "stopped on an error";
  return (graph && ACTIVITY[graph]) || "working";
}

/** The verb of a step that works through items (`ITEM_STEPS`, lib/run-trace.ts): « reading 75 / 486 ». */
const ITEM_VERBS: Record<string, string> = {
  read_feedback: "reading",
  retrieve_sections: "grounding",
  write_requests: "writing",
  name_themes: "naming",
  assess_impact: "assessing",
  propose_moscow: "proposing",
  explain_ranks: "explaining",
};
export const itemVerb = (node: string): string => ITEM_VERBS[node] ?? "done";

/** 2 901: thousands apart by a narrow space, as a terminal would print them. */
export function grouped(n: number): string {
  return Math.round(n)
    .toString()
    .replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}

/** A run clock, from its start: 0:07, 12:03, 1:02:09. */
export function clock(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const pad = (n: number) => String(n).padStart(2, "0");
  const [h, m, r] = [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60];
  return h > 0 ? `${h}:${pad(m)}:${pad(r)}` : `${m}:${pad(r)}`;
}

/** Time left, rounded the way a person reads it: « 40 s left », « ~33 min left », « ~1 h 05 left ». */
export function left(seconds: number): string {
  if (seconds < 60) return `${Math.max(1, Math.round(seconds))} s left`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `~${minutes} min left`;
  return `~${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, "0")} left`;
}

/** A node's `counts` as the log prints them: « pending 486 · extracted 25 ». */
export function countsText(counts: Record<string, number> | undefined): string {
  return Object.entries(counts ?? {})
    .map(([key, value]) => `${key} ${grouped(value)}`)
    .join(" · ");
}
