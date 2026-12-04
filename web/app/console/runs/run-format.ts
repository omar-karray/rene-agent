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
  if (run.graph === "prioritize") {
    const parts = [`${num(s, "saved") ?? 0}/${num(s, "candidates") ?? 0} scored`, `${num(s, "explained") ?? 0} explained`];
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
