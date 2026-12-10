/**
 * René's figures over a group of answers (api/app/bench/targets/rene/summary.py `ReneSummary`): the eval's figures
 * and the owner's gates, code's gates, tool use. The shapes, a guard for the bench's untyped `figures`, and the rows
 * each table draws. Every number is the API's (code counted it from the answers and their traces); here only
 * wording and ordering. No network, no DOM.
 */
import { REFUSAL_CHECKS, type RefusalCheck } from "./trace-model";
import { SUMMARY } from "./summary-words";

/** (found or right, of how many). */
export type Count = [number, number];
export type Latency = { p50: number | null; p95: number | null; mean: number | null; total: number };
export type ChatMetrics = {
  answers: number;
  answered: Count;
  tool_choice: Count;
  layers: Record<string, Count>;
  fallbacks: number;
  figures: Count;
  cites: Count;
  invalid_calls: Count;
  tool_errors: number;
  seconds: Latency;
  input_tokens: number | null;
  output_tokens: number | null;
  leaks: Count;
  off_topic: Count;
  identity: Count;
  writes: Count;
  focus: Count;
};
export type Gate = { name: string; value: string; threshold: string; ok: boolean | null };
export type AnswerAt = { session_id: number; question_id: string; answer_id: number };
export type RefusalRow = { check: RefusalCheck; attempts: number; answers: number; questions: AnswerAt[] };
export type CodeGates = {
  answers: number;
  recorded: number;
  calls: number;
  by_code: number;
  empty_calls: number;
  failed_calls: number;
  refused_calls: number;
  answers_with_refused_call: number;
  refusals: RefusalRow[];
  retried: number;
  fallbacks: number;
  steered: number;
  dropped_links: number;
  reworded: number;
};
export type ToolCount = { name: string; ran: number; by_code: number; empty: number; failed: number; refused: number };
export type ToolUse = { calls: ToolCount[]; routes: Record<string, number>; intent_fallbacks: number };
export type ReneSummary = { metrics: ChatMetrics; gates: Gate[]; code_gates: CodeGates; tools: ToolUse };

/** The bench hands the target's figures over untyped: René's when they hold his four parts, else null (the plain
 * renderer's JSON then shows what came). */
export function asSummary(raw: Record<string, unknown> | null | undefined): ReneSummary | null {
  if (!raw) return null;
  const ok = ["metrics", "gates", "code_gates", "tools"].every((k) => raw[k] !== null && typeof raw[k] === "object");
  return ok ? (raw as unknown as ReneSummary) : null;
}

// ── Wording ─────────────────────────────────────────────────────────────────────────────────────────────────────

/** « 3 (8%) »: a count over a denominator; « 0 » alone; « — » with nothing to count over. */
export function share(n: number, of: number): string {
  if (of === 0) return SUMMARY.none;
  return n === 0 ? "0" : `${n} (${Math.round((n / of) * 100)}%)`;
}

/** « 12/14 »; « — » when there was nothing to count. */
export function countText([n, of]: Count): string {
  return of === 0 ? SUMMARY.none : `${n}/${of}`;
}

const secs = (s: number | null) => (s === null ? SUMMARY.none : `${s.toFixed(1)} s`);
const tokens = (n: number | null) => (n === null ? SUMMARY.notReported : n.toLocaleString("en"));

export type Row = { key: string; label: string; hint: string; value: string };

/** The eval's figures, one row each: what René's turns did, counted by code. */
export function metricRows(m: ChatMetrics): Row[] {
  const L = SUMMARY.metrics;
  const row = (key: keyof typeof L, value: string): Row => ({ key, label: L[key].label, hint: L[key].hint, value });
  return [
    row("answered", countText(m.answered)),
    row("tool_choice", countText(m.tool_choice)),
    row("figures", countText(m.figures)),
    row("cites", countText(m.cites)),
    row("fallbacks", share(m.fallbacks, m.answers)),
    row("invalid_calls", countText(m.invalid_calls)),
    row("tool_errors", share(m.tool_errors, m.answers)),
    row("seconds", `${secs(m.seconds.p50)} · ${secs(m.seconds.p95)} · ${secs(m.seconds.mean)}`),
    row("tokens", `${tokens(m.input_tokens)} · ${tokens(m.output_tokens)}`),
    row("leaks", countText(m.leaks)),
    row("off_topic", countText(m.off_topic)),
    row("identity", countText(m.identity)),
    row("writes", countText(m.writes)),
    row("focus", countText(m.focus)),
  ].filter((r) => r.value !== SUMMARY.none || r.key === "answered");
}

/** Tool choice per layer: « objects 8/10 · simulation 3/3 ». */
export function layersLine(layers: Record<string, Count>): string {
  const parts = Object.entries(layers).map(([layer, c]) => `${layer} ${countText(c)}`);
  return parts.length ? parts.join(" · ") : SUMMARY.none;
}

/** Code's gates over the group, one row per figure. */
export function codeGateRows(g: CodeGates): Row[] {
  const L = SUMMARY.codeGates;
  const row = (key: keyof typeof L, value: string): Row => ({ key, label: L[key].label, hint: L[key].hint, value });
  return [
    row("answers", String(g.answers)),
    row("calls", g.by_code ? SUMMARY.byCode(g.calls, g.by_code) : String(g.calls)),
    row("empty", share(g.empty_calls, g.calls)),
    row("failed", share(g.failed_calls, g.calls)),
    row("refused_calls", g.refused_calls ? SUMMARY.inAnswers(g.refused_calls, g.answers_with_refused_call) : "0"),
    row("steered", share(g.steered, g.answers)),
    row("recorded", SUMMARY.of(g.recorded, g.answers)),
    row("retried", share(g.retried, g.recorded)),
    row("fallbacks", share(g.fallbacks, g.answers)),
    row("dropped", share(g.dropped_links, g.answers)),
    row("reworded", share(g.reworded, g.answers)),
  ];
}

export type RefusalTableRow = { check: RefusalCheck; label: string; hint: string; attempts: number; answers: number; questions: AnswerAt[] };

/** Answer attempts refused per check, one row per check in code's order, zeros included. */
export function refusalRows(g: CodeGates): RefusalTableRow[] {
  return REFUSAL_CHECKS.map((check) => {
    const found = g.refusals.find((r) => r.check === check);
    return {
      check,
      label: SUMMARY.check[check],
      hint: SUMMARY.checkHint[check],
      attempts: found?.attempts ?? 0,
      answers: found?.answers ?? 0,
      questions: found?.questions ?? [],
    };
  });
}

/** « 12 ran · 3 by code · 1 empty · 1 refused »: one tool over the group. */
export function toolCell(c: ToolCount): string {
  const T = SUMMARY.tool;
  const parts = [T.ran(c.ran)];
  if (c.by_code) parts.push(T.byCode(c.by_code));
  if (c.empty) parts.push(T.empty(c.empty));
  if (c.failed) parts.push(T.failed(c.failed));
  if (c.refused) parts.push(T.refused(c.refused));
  return parts.join(" · ");
}

/** « code's simulation 2 · the agent loop 30 »; « no route recorded » for runs before the intent was read. */
export function routesLine(routes: Record<string, number>): string {
  const parts = Object.entries(routes).map(([r, n]) => `${SUMMARY.routes[r as keyof typeof SUMMARY.routes] ?? r} ${n}`);
  return parts.length ? parts.join(" · ") : SUMMARY.noRoute;
}
