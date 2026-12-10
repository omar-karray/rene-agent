/**
 * The comparison (`GET /console/bench/results/compare`), as the page reads it: the difference in words, the chart's
 * rows, what changed, the two verdicts of a question, and what the picker asks. Every number is the API's; here only
 * wording and ordering. No network, no DOM.
 */
import type { Verdict } from "../api";
import { BENCH } from "../dictionary";
import { SIDE_KEYS, type Diff, type Group, type Side, type SideKey, type SideTally, type Versus, type VersusArgs, type VersusQuestion } from "./types";

const W = BENCH.results.versus;
const MINUS = "−";
const signed = (n: number) => (n > 0 ? `+${n}` : n < 0 ? `${MINUS}${-n}` : "0");

/** « +5 pass, −3 fail »: side B against side A, the counts that moved; « no difference » when none did. */
export function diffLine(diff: Diff): string {
  const parts = (
    [
      ["passed", W.tally.pass],
      ["partial", W.tally.partial],
      ["failed", W.tally.fail],
      ["not_answered", W.tally.notAnswered],
    ] as const
  )
    .filter(([k]) => diff[k] !== 0)
    .map(([k, word]) => `${signed(diff[k])} ${word}`);
  return parts.length ? parts.join(", ") : W.noDifference;
}

/** « 8 pass · 2 partial · 1 fail · 1 not answered »: one side's tally. */
export function tallyLine(t: SideTally): string {
  const parts = [`${t.passed} ${W.tally.pass}`, `${t.partial} ${W.tally.partial}`, `${t.failed} ${W.tally.fail}`];
  if (t.not_answered) parts.push(`${t.not_answered} ${W.tally.notAnswered}`);
  return parts.join(" · ");
}

/** « 83% »; « — » when nothing was judged. */
export function rate(t: SideTally | null | undefined): string {
  return !t || t.pass_rate === null ? BENCH.common.none : `${Math.round(t.pass_rate * 100)}%`;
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

/** A side by its key; the API always sends both, a placeholder keeps the view whole if one is missing. */
export function sideOf(v: Pick<Versus, "sides">, key: SideKey): Side {
  return (
    v.sides.find((s) => s.key === key) ?? { key, label: key.toUpperCase(), description: null, models: [], provider: null, variants: [], sessions: [] }
  );
}

// ── The chart's rows ────────────────────────────────────────────────────────────────────────────────────────────

export type ChartRow = {
  name: string;
  /** Pass rate in percent, one decimal; null: that side judged nothing in the group (no bar). */
  a: number | null;
  b: number | null;
  group: Group;
};

const percentOf = (t: SideTally) => (t.pass_rate === null ? null : Math.round(t.pass_rate * 1000) / 10);

export function chartRows(v: Versus): ChartRow[] {
  return v.groups.map((g) => ({ name: g.name, a: percentOf(g.a), b: percentOf(g.b), group: g }));
}

/** The questions of a group whose two sides' verdicts differ, as the API lists them. */
export function changedIn(g: Group): VersusQuestion[] {
  return g.questions.filter((q) => q.change);
}

/** A question's two verdicts, side A then side B: two sides are not a before and an after, so the view writes
 * « A pass / B partial », never an arrow. A side with no verdict reads « — ». */
export function sideVerdicts(q: VersusQuestion): { side: SideKey; verdict: Verdict | null }[] {
  return SIDE_KEYS.map((side) => ({ side, verdict: q[side]?.verdict ?? null }));
}

/** The same in words, for a title or a screen reader: « A pass / B partial ». */
export function verdictsLine(q: VersusQuestion): string {
  return sideVerdicts(q)
    .map(({ side, verdict }) => `${side.toUpperCase()} ${verdict ?? BENCH.common.none}`)
    .join(" / ");
}

// ── The picker ──────────────────────────────────────────────────────────────────────────────────────────────────

/** Model against model reads the selection at the top of Results; two runs compares one session with another. */
export type VersusMode = "models" | "runs";
export type Sides = { a: number; b: number };

/** The query for a mode: model against model follows `given` (the top selection); two runs asks its two sessions once
 * both are chosen, and nothing (null) before, so it never shows the other mode's answer in its place. */
export function versusArgs(mode: VersusMode, given: readonly number[] | null, sides: Sides | null): VersusArgs | null {
  if (mode === "models") return { sessions: given?.length ? [...given] : null };
  return sides ? { a: sides.a, b: sides.b } : null;
}

/** « 138 », « #138 »: a side as the API reads it, a plain session id; null when the words are not one. */
export function parseSide(text: string | null | undefined): number | null {
  const m = /^\s*#?(\d+)\s*$/.exec(text ?? "");
  return m ? Number(m[1]) : null;
}
