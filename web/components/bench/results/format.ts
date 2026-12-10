/**
 * How Results writes a number: a rate, seconds, tokens, a « not answered » total, the PO's grades in a line. Every
 * number is the API's (code counted it); here only its wording, so each table and tile says it the same way.
 */
import type { Grade, GradeStats, NotAnswered } from "../api";
import { BENCH } from "../dictionary";

const W = BENCH.common;

/** « 83% »; « — » when nothing was judged. */
export function percent(rate: number | null | undefined): string {
  return rate === null || rate === undefined ? W.none : `${Math.round(rate * 100)}%`;
}

/** « 12.3 s »; « — » when no answer was timed. */
export function secs(value: number | null | undefined): string {
  return value === null || value === undefined ? W.none : W.seconds(value);
}

/** « 12,000 »; null when a provider did not report its tokens (a partial sum would understate). */
export function tokens(n: number | null | undefined): string | null {
  return n === null || n === undefined ? null : Math.round(n).toLocaleString("en");
}

/** Not answered, every kind together. */
export function notAnsweredTotal(kinds: Partial<Record<NotAnswered, number>> | undefined): number {
  return Object.values(kinds ?? {}).reduce((n, v) => n + (v ?? 0), 0);
}

/** « mean 4.2 · 80 % at 4+ · graded 10 of 12 »: the PO's grades over a group; null when nothing is graded yet. */
export function gradesLine(g: GradeStats | null | undefined): string | null {
  if (!g || g.graded === 0 || g.mean === null) return null;
  return BENCH.results.grades.line(W.mean(g.mean), g.good_share === null ? W.none : W.goodShare(g.good_share), g.graded, g.answered);
}

/** « 😞 0 · 😕 1 · 😐 2 · 🙂 5 · 🤩 2 »: how many answers got each grade, in the scale's order. */
export function gradeCounts(g: GradeStats | null | undefined, scale: readonly Grade[]): string | null {
  if (!g || g.graded === 0 || scale.length === 0) return null;
  return scale.map((step) => `${step.emoji} ${g.counts[String(step.value)] ?? 0}`).join(" · ");
}
