/**
 * The pass across sets (`GET /console/bench/results`), as the page reads it: the headline tile per model, what keeps
 * the pass from being whole, the rows of each chart and table, the selection. Every number is the API's; here only
 * picking, ordering and wording. No network, no DOM.
 */
import type { GradeStats } from "../api";
import { BENCH } from "../dictionary";
import { modelColors, type ModelColor } from "./colors";
import { notAnsweredTotal, percent, secs, tokens } from "./format";
import type { Missed, Results, SessionRef, TrendPoint } from "./types";

const W = BENCH.results;

/** A model's short name (« gemma-4-26b-a4b »), its key when the selection does not name it. */
export function nameOf(r: Pick<Results, "models">, key: string): string {
  return r.models.find((m) => m.key === key)?.name ?? key;
}

/** The session behind an id, as the selection names it (its name, description, model, area). */
export function sessionOf(r: Pick<Results, "selection">, id: number): SessionRef | undefined {
  return r.selection.sessions.find((s) => s.session_id === id);
}

// ── The headline ────────────────────────────────────────────────────────────────────────────────────────────────

export type Tile = {
  key: string;
  name: string;
  provider: string;
  color: ModelColor;
  variants: string[];
  passRate: string;
  passLine: string;
  answered: string;
  notAnswered: number;
  median: string;
  /** « 1,200 in · 90 out »; null: tokens not reported. */
  tokens: string | null;
  grades: GradeStats;
};

export function tiles(r: Results): Tile[] {
  const colors = modelColors(r.models);
  return r.models.map((m) => {
    const s = r.summary[m.key];
    const speed = r.speed[m.key];
    const inPer = tokens(speed?.input_per_answer);
    const outPer = tokens(speed?.output_per_answer);
    return {
      key: m.key,
      name: m.name,
      provider: m.provider,
      color: colors.get(m.key) ?? "model-other",
      variants: m.variants,
      passRate: percent(s?.pass_rate),
      passLine: W.tiles.passLine(s?.tally.passed ?? 0, s?.judged ?? 0),
      answered: `${s?.answered ?? 0}/${s?.asked ?? 0}`,
      notAnswered: notAnsweredTotal(s?.tally.not_answered),
      median: secs(speed?.p50),
      tokens: inPer !== null && outPer !== null ? `${inPer} in · ${outPer} out` : null,
      grades: s?.grades ?? { answered: 0, graded: 0, mean: null, counts: {}, good_share: null },
    };
  });
}

// ── What keeps the pass from being whole ────────────────────────────────────────────────────────────────────────

/** « 44 answers not answered: mistral-medium out of credits (402); ask them again from their session »; null when
 * every turn got its chance. */
export function unansweredLine(r: Results): string | null {
  const total = r.unanswered.reduce((n, u) => n + u.count, 0);
  if (total === 0) return null;
  const many = r.unanswered.length > 1;
  return W.banner.unanswered(
    total,
    r.unanswered.map((u) => `${many ? `${u.count} ` : ""}${nameOf(r, u.model)} ${u.cause}`),
  );
}

/** Why the pass is not complete, beside what was not answered: areas with no session, a model with no session on a
 * set the others answered, questions never asked, answers still running. Empty when complete. */
export function incompleteLines(r: Results): string[] {
  const lines: string[] = [];
  if (r.selection.missing.length) lines.push(W.banner.noSessionOn(r.selection.missing));
  for (const m of r.models) {
    const missing = r.coverage[m.key]?.missing ?? [];
    if (missing.length) lines.push(W.banner.modelMissing(m.name, missing));
  }
  let unasked = 0;
  let running = 0;
  for (const row of r.completeness) {
    for (const [key, c] of Object.entries(row.models)) {
      if (r.coverage[key]?.missing.includes(row.session_id)) continue; // said above
      unasked += c.unasked;
      running += c.running;
    }
  }
  if (unasked) lines.push(W.banner.unasked(unasked));
  if (running) lines.push(W.banner.running(running));
  return lines;
}

/** Any answer still running: the page reads the results again until none is. */
export function anyRunning(r: Results): boolean {
  return r.completeness.some((row) => Object.values(row.models).some((c) => c.running > 0));
}

// ── Why it missed ───────────────────────────────────────────────────────────────────────────────────────────────

export type MissRow = { check: string; label: string; total: number; counts: Record<string, number>; questions: Record<string, Missed[]> };

/** One row per failed check, the most failed first (all models together), each model's count and answers. The
 * checks are the target's; `labels` says them in words when its renderer knows them, else the check's name. */
export function missRows(r: Results, labels: Readonly<Record<string, string>> = {}): MissRow[] {
  const rows = new Map<string, MissRow>();
  for (const m of r.models) {
    for (const miss of r.why[m.key] ?? []) {
      const row = rows.get(miss.check) ?? { check: miss.check, label: labels[miss.check] ?? miss.check, total: 0, counts: {}, questions: {} };
      row.total += miss.count;
      row.counts[m.key] = miss.count;
      row.questions[m.key] = miss.questions;
      rows.set(miss.check, row);
    }
  }
  return [...rows.values()].sort((a, b) => b.total - a.total || a.check.localeCompare(b.check));
}

// ── Speed ───────────────────────────────────────────────────────────────────────────────────────────────────────

export type SpeedRow = { stat: "p50" | "p95"; label: string; values: Record<string, number | null> };

/** Two groups, the median and the 95th percentile, one bar per model in each: one unit (seconds), one axis. */
export function speedRows(r: Results): SpeedRow[] {
  const pick = (stat: "p50" | "p95") => Object.fromEntries(r.models.map((m) => [m.key, r.speed[m.key]?.[stat] ?? null]));
  return [
    { stat: "p50", label: W.speed.median, values: pick("p50") },
    { stat: "p95", label: W.speed.p95, values: pick("p95") },
  ];
}

// ── The trend ───────────────────────────────────────────────────────────────────────────────────────────────────

export type TrendRow = { version: number; label: string; values: Record<string, number | null>; points: Record<string, TrendPoint> };

/** One row per version any model has a point at, oldest first; each model's pass rate in percent there. */
export function trendRows(r: Results): TrendRow[] {
  const trend = r.trend ?? [];
  const versions = [...new Set(trend.flatMap((s) => s.points.map((p) => p.version)))].sort((a, b) => a - b);
  return versions.map((version) => {
    const points: Record<string, TrendPoint> = {};
    const values: Record<string, number | null> = {};
    for (const s of trend) {
      const point = s.points.find((p) => p.version === version);
      if (point) points[s.model] = point;
      values[s.model] = !point || point.pass_rate === null ? null : Math.round(point.pass_rate * 1000) / 10;
    }
    return { version, label: `v${version}`, values, points };
  });
}

// ── The selection ───────────────────────────────────────────────────────────────────────────────────────────────

/** « 112, 113 114 » → [112, 113, 114]; null when one is not a session id. Duplicates are kept once. */
export function parseSessionIds(text: string | null | undefined): number[] | null {
  const parts = (text ?? "").split(/[\s,]+/).filter(Boolean);
  if (!parts.every((p) => /^\d+$/.test(p))) return null;
  return [...new Set(parts.map(Number))];
}

/** The data source line: what was read and how it was chosen. */
export function sourceLine(r: Results): string {
  return W.selection.source(r.selection.line, W.selection.reads(r.selection.sessions.map((s) => s.session_id)));
}
