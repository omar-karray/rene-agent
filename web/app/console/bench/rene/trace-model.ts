/**
 * René's trace of a turn and the facts code read in one answer, as his adapter serves them
 * (api/app/bench/targets/rene/trace.py `Trace`, checks.py `_facts`), and the pure wording the trace view draws from.
 * The API sends them as `Record<string, unknown>` (the bench core knows nothing of René): `asTrace` and `asFacts`
 * read them defensively, so an older or foreign shape shows nothing rather than breaking the page. Every number is
 * the API's; here only wording and order.
 */
import { TRACE } from "./trace-words";

export type RefusalCheck = "invented_figure" | "computing" | "link" | "story_form" | "other";
export const REFUSAL_CHECKS: readonly RefusalCheck[] = ["invented_figure", "computing", "link", "story_form", "other"];

export type CallOutcome = "ran" | "empty" | "failed" | "refused";
export type TraceCall = {
  name: string;
  args: Record<string, unknown>;
  outcome: CallOutcome;
  /** Ran or empty: the count its chip showed. */
  rows: number | null;
  /** Failed: the tool's error; refused: the message the model got. */
  detail: string | null;
  ms: number | null;
  /** A prefetch: code called it before the model's first round. */
  by_code: boolean;
};
export type RefusedAttempt = { attempt: number; checks: RefusalCheck[]; reason: string };
/** The PO's intent as René's `read_intent` step read it (TC.36); each field null when unrecorded. */
export type TraceIntent = {
  kind: string | null;
  source: string | null;
  confidence: string | null;
  route: string | null;
  fallback: string | null;
  seconds: number | null;
};
export type Trace = {
  /** Those that ran, in order, then those code refused (the run does not record where they fell). */
  calls: TraceCall[];
  /** Refused calls the run counts but does not name (a run before ADR-100). */
  unlisted_refused: number;
  intent: TraceIntent | null;
  steered: string | null;
  rounds: number | null;
  /** The run records its refused attempts (ADR-099); false: an older run, unknown. */
  attempts_recorded: boolean;
  attempts: RefusedAttempt[];
  /** Both attempts refused: code's answer replaced the model's; null: no answer yet. */
  fallback: boolean | null;
  clarified: boolean | null;
  dropped_links: string[];
  reworded: string[];
  retried: boolean;
  checks: RefusalCheck[];
};

/** What code counted in one answer: figures and cites found of those expected, the checks that refused it. */
export type AnswerFacts = { figures: [number, number]; cites: [number, number]; refused_by: RefusalCheck[] };

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const isCount = (v: unknown): v is [number, number] =>
  Array.isArray(v) && v.length === 2 && v.every((n) => typeof n === "number");

/** The trace the API served, when it has René's shape; null otherwise. */
export function asTrace(raw: Record<string, unknown> | null): Trace | null {
  if (!raw || !Array.isArray(raw.calls) || !Array.isArray(raw.attempts)) return null;
  return raw as unknown as Trace;
}

/** The facts of a score, when they have René's shape; null otherwise (nothing counted, or another target's). */
export function asFacts(raw: Record<string, unknown> | undefined): AnswerFacts | null {
  if (!isObject(raw) || !isCount(raw.figures) || !isCount(raw.cites)) return null;
  const refused = Array.isArray(raw.refused_by) ? (raw.refused_by.filter((c) => typeof c === "string") as RefusalCheck[]) : [];
  return { figures: raw.figures, cites: raw.cites, refused_by: refused };
}

/** « ref=REQ-3, status=new »: a call's arguments as the model sent them, strings bare, anything else as JSON. */
export function argsText(args: Record<string, unknown>): string {
  return Object.entries(args)
    .map(([k, v]) => `${k}=${typeof v === "string" ? v : JSON.stringify(v)}`)
    .join(", ");
}

/** « ran · 8 rows », « empty », « failed », « refused by code »: what came of one call. */
export function outcomeText(call: TraceCall): string {
  return call.outcome === "ran" ? TRACE.outcome.ran(call.rows) : TRACE.outcome[call.outcome];
}

/** « invented figure, link »: the checks an attempt failed. */
export function checksText(checks: readonly RefusalCheck[]): string {
  return checks.map((c) => TRACE.check[c] ?? c).join(", ");
}

/** How the answer got past code's check: first try, a retry, code's fallback, or unknown (an older run). */
export function attemptsLine(trace: Trace): string {
  const w = TRACE.attempts;
  if (!trace.attempts_recorded) return w.unrecorded;
  if (trace.attempts.length === 0) return trace.fallback === null ? w.noAnswer : w.firstTry;
  if (trace.retried) return w.retried(checksText(trace.attempts[0].checks));
  if (trace.fallback) return w.fellBack(checksText(trace.checks));
  return w.refused(trace.attempts.length, checksText(trace.checks));
}

/** « what_if by code → simulation », « change by model (medium) → agent: low confidence ». */
export function intentText(intent: TraceIntent): string {
  const by = intent.source === "model" && intent.confidence ? `model (${intent.confidence})` : (intent.source ?? "?");
  const route = intent.fallback ? `${intent.route ?? "agent"}: ${intent.fallback}` : (intent.route ?? "?");
  return TRACE.intentBy(intent.kind ?? "?", by, route);
}

/** The trace in one line: « 3 calls · 1 refused by code · steered · attempt 1 refused (link), the retry passed ». */
export function traceSummary(trace: Trace): string {
  const w = TRACE.summary;
  const ran = trace.calls.filter((c) => c.outcome !== "refused");
  const refused = trace.calls.length - ran.length + trace.unlisted_refused;
  const failed = ran.filter((c) => c.outcome === "failed").length;
  const parts = [w.calls(ran.length)];
  if (trace.intent?.kind) parts.unshift(w.readAs(trace.intent.kind));
  if (failed) parts.push(w.failed(failed));
  if (refused) parts.push(w.refused(refused));
  if (trace.steered) parts.push(w.steered);
  parts.push(attemptsLine(trace));
  if (trace.dropped_links.length) parts.push(w.dropped(trace.dropped_links.length));
  if (trace.reworded.length) parts.push(w.reworded(trace.reworded.length));
  return parts.join(" · ");
}

/** « figures 1/2 · cites 1/1 · refused by code's check: link »: what code counted in one answer, in a line. */
export function factsLine(facts: AnswerFacts): string {
  const w = TRACE.facts;
  const parts = [];
  if (facts.figures[1]) parts.push(w.figures(...facts.figures));
  if (facts.cites[1]) parts.push(w.cites(...facts.cites));
  if (facts.refused_by.length) parts.push(w.refusedBy(checksText(facts.refused_by)));
  return parts.join(" · ");
}

/** Whether the trace has anything code refused or mended: the folded line is then marked. */
export function codeStepped(trace: Trace): boolean {
  return (
    trace.unlisted_refused > 0 ||
    trace.calls.some((c) => c.outcome === "refused") ||
    trace.attempts.length > 0 ||
    trace.dropped_links.length > 0 ||
    trace.reworded.length > 0
  );
}
