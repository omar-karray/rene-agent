/**
 * « Results », the comparison (TC.34 part 8, ADR-120): two sides side by side, as the console reads them. The shapes of
 * `GET /console/bench/results/compare` (api/app/bench/versus.py) and the pure helpers of the view: every number is the
 * API's (code counted it from the stored answers); here only colours, wording, ordering and the rows the chart, the
 * tables and the side panel draw. A side is a model over the selection, or one session (its name, its description):
 * no decks since a session is one model. What each side's answers did on the way (René: the tools, code's gates) is the
 * target's (`target`), drawn by its renderer. No network, no DOM: `node --test` runs lib/bench-versus.test.ts.
 */

import type { GradeStats, ModelColor, NotAnswered, TargetFigures } from "./bench-results";

export type SideKey = "a" | "b";
export const SIDE_KEYS: readonly SideKey[] = ["a", "b"];
export type VersusVerdict = "pass" | "partial" | "fail";
/** A side: a model over the selection, or one session. `label`: the model, or the session's name. */
export type Side = {
  key: SideKey;
  label: string;
  description: string | null;
  models: string[];
  provider: string | null;
  variants: string[];
  sessions: number[];
};
export type SideTally = {
  passed: number;
  partial: number;
  failed: number;
  not_answered: number;
  judged: number;
  pass_rate: number | null;
  grades?: GradeStats;
};
/** One side's answer to a question: code's verdict and the PO's grade, side by side, never merged. */
export type Cell = {
  session_id: number;
  set_id: string;
  question_id: string;
  answer_id: number;
  model: string;
  verdict: VersusVerdict | null;
  not_answered: NotAnswered | null;
  reasons: string[];
  grade?: number | null;
  comment?: string | null;
};
export type VersusQuestion = { key: string; label: string; text: string; group: string; a: Cell | null; b: Cell | null; change: string | null };
export type Group = { name: string; a: SideTally; b: SideTally; questions: VersusQuestion[]; changed: string[] };
export type Versus = {
  mode: "pass" | "sessions";
  line: string;
  sides: Side[];
  group_by: "area" | "layer";
  totals: Record<SideKey, SideTally>;
  diff: { passed: number; partial: number; failed: number; not_answered: number };
  groups: Group[];
  changed: VersusQuestion[];
  /** Each side's target figures (René: his tools, the intent's routes, code's gates). */
  target: Partial<Record<SideKey, TargetFigures>>;
};

// ── Colour: the two models' tokens, by provider as everywhere in Results ──────────────────────────────────────────

/** Each side's token: the self-hosted model's `--model-1`, the cloud's `--model-2` (as `modelColors` gives them);
 * two sides on one provider (a prompt change, two sessions of one model) take the two tokens in order, A then B. */
export function sideColors(sides: readonly Pick<Side, "provider">[]): Record<SideKey, ModelColor> {
  const of = (s: Pick<Side, "provider"> | undefined): ModelColor => (s?.provider === "local" ? "model-1" : "model-2");
  const a = of(sides[0]);
  const b = of(sides[1]);
  return a === b ? { a: "model-1", b: "model-2" } : { a, b };
}

// ── Wording ─────────────────────────────────────────────────────────────────────────────────────────────────────

const MINUS = "−";
const signed = (n: number) => (n > 0 ? `+${n}` : n < 0 ? `${MINUS}${-n}` : "0");

/** « +5 pass, −3 fail »: side B against side A, the counts that moved; « no difference » when none did. */
export function diffLine(diff: Versus["diff"]): string {
  const parts = (
    [
      ["passed", "pass"],
      ["partial", "partial"],
      ["failed", "fail"],
      ["not_answered", "not answered"],
    ] as const
  )
    .filter(([k]) => diff[k] !== 0)
    .map(([k, word]) => `${signed(diff[k])} ${word}`);
  return parts.length ? parts.join(", ") : "no difference";
}

/** « 8 pass · 2 partial · 1 fail · 1 not answered »: one side's tally. */
export function tallyLine(t: SideTally): string {
  const parts = [`${t.passed} pass`, `${t.partial} partial`, `${t.failed} fail`];
  if (t.not_answered) parts.push(`${t.not_answered} not answered`);
  return parts.join(" · ");
}

/** « 83% »; « — » when nothing was judged. */
export function rate(t: SideTally | null | undefined): string {
  return !t || t.pass_rate === null ? "—" : `${Math.round(t.pass_rate * 100)}%`;
}

/** The difference of two tallies in a group, B minus A, as `diffLine` says it. */
export function groupDiff(g: Group): string {
  return diffLine({
    passed: g.b.passed - g.a.passed,
    partial: g.b.partial - g.a.partial,
    failed: g.b.failed - g.a.failed,
    not_answered: g.b.not_answered - g.a.not_answered,
  });
}

// ── The chart's rows ────────────────────────────────────────────────────────────────────────────────────────────

export type ChartRow = {
  name: string;
  /** Pass rate in percent, one decimal; null: that side judged nothing in the group (no bar). */
  a: number | null;
  b: number | null;
  group: Group;
};

const percent = (t: SideTally) => (t.pass_rate === null ? null : Math.round(t.pass_rate * 1000) / 10);

export function chartRows(v: Versus): ChartRow[] {
  return v.groups.map((g) => ({ name: g.name, a: percent(g.a), b: percent(g.b), group: g }));
}

/** The questions of a group whose two sides' verdicts differ, as the API lists them. */
export function changedIn(g: Group): VersusQuestion[] {
  return g.questions.filter((q) => q.change);
}

/** A question's two verdicts, side A then side B, each with its letter: two sides are not a before and an after, so
 * the view writes « A pass / B partial », never an arrow. A side with no verdict reads « — ». */
export function sideVerdicts(q: VersusQuestion): { side: SideKey; verdict: VersusVerdict | null }[] {
  return SIDE_KEYS.map((side) => ({ side, verdict: q[side]?.verdict ?? null }));
}

/** The same in words, for a title or a screen reader: « A pass / B partial ». */
export function verdictsLine(q: VersusQuestion): string {
  return sideVerdicts(q)
    .map(({ side, verdict }) => `${side.toUpperCase()} ${verdict ?? "—"}`)
    .join(" / ");
}

// ── The picker ──────────────────────────────────────────────────────────────────────────────────────────────────

/** Model against model reads the selection at the top of Results; two runs compares session A with session B. */
export type VersusMode = "models" | "runs";
/** What the comparison asks the API: the top selection's sessions (null: the default pass), or two sessions. */
export type VersusArgs = { sessions: number[] | null } | { a: number; b: number };

/** The query for a mode: model against model follows `given` (the top selection); two runs asks its two sides once
 * compared, and nothing (null) before, so it never shows the other mode's answer in its place. */
export function versusArgs(mode: VersusMode, given: number[] | null, sides: { a: number; b: number } | null): VersusArgs | null {
  if (mode === "models") return { sessions: given?.length ? given : null };
  return sides ? { a: sides.a, b: sides.b } : null;
}

/** « 138 », « #138 »: a side as the API reads it, a session id; null when the words are not one (a deck, `138:a`, is
 * no side since a session is one model). */
export function parseSide(text: string): number | null {
  const m = /^\s*#?(\d+)\s*$/.exec(text);
  return m ? Number(m[1]) : null;
}

/** The sessions a group's questions sit in: what the side panel reads (their answers, their traces). */
export function sessionsOf(g: Group): number[] {
  const ids = new Set<number>();
  for (const q of g.questions) for (const c of [q.a, q.b]) if (c) ids.add(c.session_id);
  return [...ids].sort((x, y) => x - y);
}
