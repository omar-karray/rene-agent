/**
 * « Results » (ADR-096, ADR-120): one bench pass across sets, model against model, as the console reads it. The shapes
 * of `GET /console/bench/results` (api/app/bench/results.py) and the pure helpers of the view: every number is the
 * API's (code counted it from the stored answers); here only picking, ordering, formatting and the rows each chart and
 * table draws. A session is one model (ADR-120): the PO's grade (1 to 5) sits beside code's verdict, never merged. What
 * is the target's own (`target`: René's gates, code's gates, tools) stays opaque here, drawn by its renderer. No
 * network, no DOM: `node --test` runs lib/bench-results.test.ts.
 */

export type NotAnswered = "provider" | "timeout" | "stopped" | "interrupted";
export type ResultsTally = {
  passed?: number;
  partial?: number;
  failed?: number;
  unscored?: number;
  unchecked?: number;
  not_answered?: Partial<Record<NotAnswered, number>>;
};
/** The PO's grades over the answered turns (api/app/bench/grade.py): mean, count per grade, share at 4 or more. */
export type GradeStats = {
  answered: number;
  graded: number;
  mean: number | null;
  counts: Record<string, number>;
  good_share: number | null;
};
/** One step of the PO's scale, as `GET /console/bench/grades` serves it (never redeclared here). The API also serves
 * an emoji per step, for other clients: the web draws an icon per value instead (`grading/grade-icon.tsx`). */
export type GradeStep = { value: number; label: string };
export type Rates = {
  tally: ResultsTally;
  asked: number;
  answered: number;
  judged: number;
  pass_rate: number | null;
  pass_or_partial_rate: number | null;
  grades: GradeStats;
};
/** The target's own figures over a group (René: gates, metrics, code's gates, tools): its renderer reads them. */
export type TargetFigures = Record<string, unknown> | null;
/** A model that answered in the selection: `provider:model`, its short name, what its answers ran with (René: the
 * tool sets' revisions). */
export type ModelRef = { key: string; provider: string; model: string; name: string; variants: string[] };
export type ModelResult = Rates & { model: string; timeouts: number };
/** A session Results reads: its name and description, its model, the area (its set) it answers. */
export type SessionRef = {
  session_id: number;
  set_id: string;
  name: string;
  description: string | null;
  model: string;
  area: string;
  source: string | null;
  version: number | null;
  created_at: string;
};
export type Selection = { mode: "default" | "given"; line: string; sessions: SessionRef[]; missing: string[] };
export type AreaRow = {
  session_id: number;
  set_id: string;
  area: string;
  version: number | null;
  models: Record<string, Rates>;
  /** The target's figures per model in this area (René: what code refused there). */
  target?: Record<string, TargetFigures>;
};
export type LayerRow = { layer: string; models: Record<string, Rates> };
export type Missed = { session_id: number; question_id: string; answer_id: number; area: string; verdict: "fail" | "partial" };
export type CheckMisses = { check: string; count: number; questions: Missed[] };
export type Speed = {
  answers: number;
  p50: number | null;
  p95: number | null;
  mean: number | null;
  total?: number;
  timeouts: number;
  input_tokens: number | null;
  output_tokens: number | null;
  input_per_answer: number | null;
  output_per_answer: number | null;
};
export type Coverage = {
  questions: number;
  asked: number;
  answered: number;
  not_answered: Partial<Record<NotAnswered, number>>;
  running: number;
  unasked: number;
  complete: boolean;
};
export type SessionCoverage = { session_id: number; area: string; models: Record<string, Coverage> };
/** `missing`: the selected sessions on a set this model has no session on. */
export type ModelCoverage = { sessions: number[]; missing: number[] };
export type TrendPoint = {
  version: number;
  pass_rate: number | null;
  passed: number;
  judged: number;
  sessions: number[];
  partial: boolean;
  missing: string[];
};
export type TrendSeries = { model: string; points: TrendPoint[] };
export type AskAgain = { session_id: number; question_id: string; answer_id: number; area: string };
export type Unanswered = { model: string; kind: NotAnswered; cause: string; count: number; questions: AskAgain[] };
export type Results = {
  selection: Selection;
  models: ModelRef[];
  summary: Record<string, ModelResult>;
  areas: AreaRow[];
  layers: LayerRow[];
  why: Record<string, CheckMisses[]>;
  speed: Record<string, Speed>;
  /** The target's figures per model over the pass (René: his gates, metrics, code's gates, tools). */
  target?: Record<string, TargetFigures>;
  completeness: SessionCoverage[];
  coverage: Record<string, ModelCoverage>;
  complete: boolean;
  unanswered: Unanswered[];
  trend?: TrendSeries[];
  trend_note?: string | null;
};

/** Where a click in the results lands: a session in the workbench, a question picked when one is named. */
export type OpenAt = { setId: string; session: number; question: string | null };

// ── Colour: one per model, by provider, never by rank ─────────────────────────────────────────────────────────────

/** A model's colour token (globals.css `--model-1`, `--model-2`, `--model-other`): the first self-hosted model is
 * always the first colour and the first cloud model the second, whatever the selection holds, so a model keeps its
 * colour from one pass to the next. Any further model is grey, told apart by its name in the legend and tables. */
export type ModelColor = "model-1" | "model-2" | "model-other";

export function modelColors(models: readonly Pick<ModelRef, "key" | "provider">[]): Map<string, ModelColor> {
  const colors = new Map<string, ModelColor>();
  let local = false;
  let cloud = false;
  for (const m of models) {
    if (m.provider === "local" && !local) {
      colors.set(m.key, "model-1");
      local = true;
    } else if (m.provider !== "local" && !cloud) {
      colors.set(m.key, "model-2");
      cloud = true;
    } else {
      colors.set(m.key, "model-other");
    }
  }
  return colors;
}

// ── Formatting ──────────────────────────────────────────────────────────────────────────────────────────────────

/** « 83% »; « — » when nothing was judged. */
export function percent(rate: number | null | undefined): string {
  return rate === null || rate === undefined ? "—" : `${Math.round(rate * 100)}%`;
}

/** « 12.3 s »; « — » when no answer was timed. */
export function secs(value: number | null | undefined): string {
  return value === null || value === undefined ? "—" : `${value.toFixed(1)} s`;
}

export function count(n: number, one: string, many = `${one}s`): string {
  return `${n.toLocaleString("en")} ${n === 1 ? one : many}`;
}

/** Not answered, every kind together. */
export function notAnsweredTotal(kinds: Partial<Record<NotAnswered, number>> | undefined): number {
  return Object.values(kinds ?? {}).reduce((n, v) => n + (v ?? 0), 0);
}

const nameOf = (r: Results, key: string) => r.models.find((m) => m.key === key)?.name ?? key;

// ── The PO's grades ─────────────────────────────────────────────────────────────────────────────────────────────

/** « 3.8 »; « — » when nothing was graded. */
export function gradeMean(stats: GradeStats | undefined): string {
  return stats?.mean === null || stats?.mean === undefined ? "—" : stats.mean.toFixed(1);
}

/** A grade given, how many times, with its word from the API's scale. */
export type GradeCount = { value: number; label: string; count: number };

/** Each grade given, the best first, with its word from the API's scale; grades never given are left out. Empty when
 * nothing was graded, or while the scale is not read. */
export function gradeCounts(stats: GradeStats | undefined, scale: readonly GradeStep[]): GradeCount[] {
  if (!stats) return [];
  return [...scale]
    .sort((x, y) => y.value - x.value)
    .map((g) => ({ value: g.value, label: g.label, count: stats.counts[String(g.value)] ?? 0 }))
    .filter((g) => g.count > 0);
}

/** The grades of a group, in parts: « graded 8 of 10 », the counts (drawn as icons), « 88% at 4+ »; null when none. */
export type GradeParts = { graded: string; counts: GradeCount[]; share: string | null };

export function gradeParts(stats: GradeStats | undefined, scale: readonly GradeStep[]): GradeParts | null {
  if (!stats || stats.graded === 0) return null;
  return {
    graded: `graded ${stats.graded} of ${stats.answered}`,
    counts: gradeCounts(stats, scale),
    share: stats.good_share === null ? null : `${percent(stats.good_share)} at 4+`,
  };
}

// ── The headline ────────────────────────────────────────────────────────────────────────────────────────────────

export type Tile = {
  key: string;
  name: string;
  provider: string;
  color: ModelColor;
  passRate: string;
  passLine: string; // « 41 of 50 judged »
  answered: string; // « 50/58 »
  notAnswered: number;
  median: string;
  tokens: string; // « 1,234 in · 56 out per answer »
  grade: string; // the mean, « 3.8 »
  grades: GradeParts | null; // « graded 8 of 10 », the counts, « 88% at 4+ »; null: not graded
};

export function tiles(r: Results, scale: readonly GradeStep[] = []): Tile[] {
  const colors = modelColors(r.models);
  return r.models.map((m) => {
    const s = r.summary[m.key];
    const speed = r.speed[m.key];
    const tokens =
      speed && speed.input_per_answer !== null && speed.output_per_answer !== null
        ? `${Math.round(speed.input_per_answer).toLocaleString("en")} in · ${Math.round(speed.output_per_answer).toLocaleString("en")} out per answer`
        : "not reported"; // the tile says « tokens » above it
    return {
      key: m.key,
      name: m.name,
      provider: m.provider,
      color: colors.get(m.key) ?? "model-other",
      passRate: percent(s.pass_rate),
      passLine: `${s.tally.passed ?? 0} of ${s.judged} judged`,
      answered: `${s.answered}/${s.asked}`,
      notAnswered: notAnsweredTotal(s.tally.not_answered),
      median: secs(speed?.p50),
      tokens,
      grade: gradeMean(s.grades),
      grades: gradeParts(s.grades, scale),
    };
  });
}

// ── What keeps the pass from being whole ────────────────────────────────────────────────────────────────────────

/** « 44 answers not answered: mistral-medium out of credits (402); ask them again from the workbench »; null when
 * every turn got its chance. */
export function unansweredLine(r: Results): string | null {
  const total = r.unanswered.reduce((n, u) => n + u.count, 0);
  if (total === 0) return null;
  const causes = r.unanswered.map((u) => `${r.unanswered.length > 1 ? `${u.count} ` : ""}${nameOf(r, u.model)} ${u.cause}`);
  return `${count(total, "answer")} not answered: ${causes.join(", ")}; ask them again from the workbench`;
}

/** Why the pass is not complete, beside what was not answered: areas with no session, a model with no session on a
 * selected session's set, questions never asked, answers still running. Empty when complete. */
export function incompleteLines(r: Results): string[] {
  const lines: string[] = [];
  if (r.selection.missing.length) lines.push(`No session yet on ${r.selection.missing.join(", ")}`);
  for (const m of r.models) {
    const missing = r.coverage[m.key]?.missing ?? [];
    if (missing.length) {
      const sets = missing.length === 1 ? "the set" : "the sets";
      lines.push(`${m.name} has no session on ${sets} of ${missing.map((id) => `#${id}`).join(", ")}`);
    }
  }
  let unasked = 0;
  let running = 0;
  for (const row of r.completeness) {
    for (const c of Object.values(row.models)) {
      unasked += c.unasked;
      running += c.running;
    }
  }
  if (unasked) lines.push(`${count(unasked, "question")} never asked to a model`);
  if (running) lines.push(`${count(running, "answer")} still running`);
  return lines;
}

/** Any answer still running: the view reads the results again until none is. */
export function anyRunning(r: Results): boolean {
  return r.completeness.some((row) => Object.values(row.models).some((c) => c.running > 0));
}

// ── Why it missed ───────────────────────────────────────────────────────────────────────────────────────────────

/** The core's own check (api/app/bench/score.py); the target's checks are named by its renderer (`checkLabels`). */
export const CORE_CHECK_LABELS: Readonly<Record<string, string>> = { answer: "answered at all" };

export type MissRow = { check: string; label: string; total: number; counts: Record<string, number>; questions: Record<string, Missed[]> };

/** One row per failed check, the most failed first (all models together), each model's count and questions. A check
 * is named by `labels` (the target's), else by the core's, else by its own name. */
export function missRows(r: Results, labels: Readonly<Record<string, string>> = {}): MissRow[] {
  const rows = new Map<string, MissRow>();
  for (const m of r.models) {
    for (const miss of r.why[m.key] ?? []) {
      const row = rows.get(miss.check) ?? {
        check: miss.check,
        label: labels[miss.check] ?? CORE_CHECK_LABELS[miss.check] ?? miss.check,
        total: 0,
        counts: {},
        questions: {},
      };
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
    { stat: "p50", label: "median (p50)", values: pick("p50") },
    { stat: "p95", label: "p95", values: pick("p95") },
  ];
}

// ── The trend ───────────────────────────────────────────────────────────────────────────────────────────────────

export type TrendRow = { version: number; label: string; values: Record<string, number | null>; points: Record<string, TrendPoint> };

/** One row per golden version any model has a point at, oldest first; each model's pass rate in percent there. */
export function trendRows(r: Results): TrendRow[] {
  const trend = r.trend ?? [];
  const versions = [...new Set(trend.flatMap((s) => s.points.map((p) => p.version)))].sort((a, b) => a - b);
  return versions.map((version) => {
    const points: Record<string, TrendPoint> = {};
    const values: Record<string, number | null> = {};
    for (const s of trend) {
      const point = s.points.find((p) => p.version === version);
      if (point) points[s.model] = point;
      values[s.model] = point?.pass_rate === null || point === undefined ? null : Math.round(point.pass_rate * 1000) / 10;
    }
    return { version, label: `v${version}`, values, points };
  });
}

// ── The selection ───────────────────────────────────────────────────────────────────────────────────────────────

/** « 112, 113 114 » → [112, 113, 114]; null when one is not a session id. Duplicates are kept once. */
export function parseSessionIds(text: string): number[] | null {
  const parts = text.split(/[\s,]+/).filter(Boolean);
  if (!parts.every((p) => /^\d+$/.test(p))) return null;
  return [...new Set(parts.map(Number))];
}

/** The data source line: what was read and how it was chosen, each session by its name. */
export function sourceLine(r: Results): string {
  const names = r.selection.sessions.map((s) => `${s.name} #${s.session_id}`);
  const read = names.length ? `${count(names.length, "session")} (${names.join(", ")})` : "no session";
  return `${r.selection.line} · reads ${read} · every number counted by code from the stored answers`;
}
