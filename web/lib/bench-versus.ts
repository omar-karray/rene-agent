/**
 * « Results », the comparison (TC.34 part 8): two sides side by side, as the console reads them. The shapes of
 * `GET /console/bench/results/compare` (api/app/bench/versus.py) and the pure helpers of the view: every number is the
 * API's (code counted it from the stored answers and their traces); here only colours, wording, ordering and the rows
 * the chart, the tables and the side panel draw. No network, no DOM: `node --test` runs lib/bench-versus.test.ts.
 */

import type { ModelColor, NotAnswered } from "./bench-results";
import type { CodeGates } from "./bench-trace";

export type SideKey = "a" | "b";
export const SIDE_KEYS: readonly SideKey[] = ["a", "b"];
export type VersusSlot = "a" | "b";
export type VersusVerdict = "pass" | "partial" | "fail";
export type Side = {
  key: SideKey;
  label: string;
  models: string[];
  provider: string | null;
  sessions: number[];
  slot: VersusSlot | null;
};
export type SideTally = { passed: number; partial: number; failed: number; not_answered: number; judged: number; pass_rate: number | null };
export type Cell = {
  session_id: number;
  set_id: string;
  question_id: string;
  answer_id: number;
  slot: VersusSlot;
  model: string;
  verdict: VersusVerdict | null;
  not_answered: NotAnswered | null;
  reasons: string[];
};
export type VersusQuestion = { key: string; label: string; text: string; group: string; a: Cell | null; b: Cell | null; change: string | null };
export type Group = { name: string; a: SideTally; b: SideTally; questions: VersusQuestion[]; changed: string[] };
export type ToolCount = { name: string; ran: number; by_code: number; empty: number; failed: number; refused: number };
export type SideTools = { calls: ToolCount[]; routes: Record<string, number>; intent_fallbacks: number; gates: CodeGates };
export type Versus = {
  mode: "pass" | "sessions";
  line: string;
  sides: Side[];
  group_by: "area" | "layer";
  totals: Record<SideKey, SideTally>;
  diff: { passed: number; partial: number; failed: number; not_answered: number };
  groups: Group[];
  changed: VersusQuestion[];
  tools: Record<SideKey, SideTools>;
};

// ── Colour: the two models' tokens, by provider as everywhere in Results ──────────────────────────────────────────

/** Each side's token: the self-hosted model's `--model-1`, the cloud's `--model-2` (as `modelColors` gives them);
 * two sides on one provider (a prompt change, two decks of one model) take the two tokens in order, A then B. */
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

/** A question's two verdicts, side A then side B, each with its letter: two models are not a before and an after,
 * so the view writes « A pass / B partial », never an arrow. A side with no verdict reads « — ». */
export function sideVerdicts(q: VersusQuestion): { side: SideKey; verdict: VersusVerdict | null }[] {
  return SIDE_KEYS.map((side) => ({ side, verdict: q[side]?.verdict ?? null }));
}

/** The same in words, for a title or a screen reader: « A pass / B partial ». */
export function verdictsLine(q: VersusQuestion): string {
  return sideVerdicts(q)
    .map(({ side, verdict }) => `${side.toUpperCase()} ${verdict ?? "—"}`)
    .join(" / ");
}

// ── The tools, per side ─────────────────────────────────────────────────────────────────────────────────────────

export type ToolRow = { name: string; a: ToolCount | null; b: ToolCount | null; total: number };

/** Every tool either side called, the most used first (both sides together). */
export function toolRows(v: Versus): ToolRow[] {
  const rows = new Map<string, ToolRow>();
  for (const key of SIDE_KEYS) {
    for (const c of v.tools[key]?.calls ?? []) {
      const row = rows.get(c.name) ?? { name: c.name, a: null, b: null, total: 0 };
      row[key] = c;
      row.total += c.ran + c.refused;
      rows.set(c.name, row);
    }
  }
  return [...rows.values()].sort((x, y) => y.total - x.total || x.name.localeCompare(y.name));
}

/** « 12 ran · 3 by code · 1 empty · 1 refused »: one tool on one side; « — » when that side never called it. */
export function toolCell(c: ToolCount | null): string {
  if (!c) return "—";
  const parts = [`${c.ran} ran`];
  if (c.by_code) parts.push(`${c.by_code} by code`);
  if (c.empty) parts.push(`${c.empty} empty`);
  if (c.failed) parts.push(`${c.failed} failed`);
  if (c.refused) parts.push(`${c.refused} refused`);
  return parts.join(" · ");
}

/** What the intent's routes are called: code made the call, or the agent loop did. */
export const ROUTE_LABELS: Record<string, string> = {
  simulation: "code's simulation",
  docs: "code's docs search",
  agent: "the agent loop",
};

/** « code's simulation 2 · the agent loop 30 »; « no route recorded » for runs before the intent was read. */
export function routesLine(routes: Record<string, number>): string {
  const parts = Object.entries(routes).map(([r, n]) => `${ROUTE_LABELS[r] ?? r} ${n}`);
  return parts.length ? parts.join(" · ") : "no route recorded";
}

// ── The picker ──────────────────────────────────────────────────────────────────────────────────────────────────

/** Model against model reads the selection at the top of Results; two runs compares side A with side B. */
export type VersusMode = "models" | "runs";
/** What the comparison asks the API: the top selection's sessions (null: the golden pass), or two sides. */
export type VersusArgs = { sessions: number[] | null } | { a: string; b: string };

/** The query for a mode: model against model follows `given` (the top selection); two runs asks its two sides once
 * compared, and nothing (null) before, so it never shows the other mode's answer in its place. */
export function versusArgs(mode: VersusMode, given: number[] | null, sides: { a: string; b: string } | null): VersusArgs | null {
  if (mode === "models") return { sessions: given?.length ? given : null };
  return sides ? { a: sides.a, b: sides.b } : null;
}

/** « 138 », « 138:a »: a side as the API reads it; null when the words are not one. */
export function parseSide(text: string): string | null {
  const m = /^\s*#?(\d+)\s*(?::\s*([abAB]))?\s*$/.exec(text);
  return m ? (m[2] ? `${m[1]}:${m[2].toLowerCase()}` : m[1]) : null;
}

/** The sessions a group's questions sit in: what the side panel reads (their answers, their traces). */
export function sessionsOf(g: Group): number[] {
  const ids = new Set<number>();
  for (const q of g.questions) for (const c of [q.a, q.b]) if (c) ids.add(c.session_id);
  return [...ids].sort((x, y) => x - y);
}
