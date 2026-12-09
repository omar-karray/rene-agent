/**
 * An answer's trace and code's gates (TC.34a), as the console reads them: the shapes the API computes
 * (api/app/bench/trace.py, `AnswerView.trace`; api/app/bench/results.py, `CodeGates`) and the pure helpers the
 * workbench's trace and the Results tables draw from. Every number is the API's (code counted it from what the runs
 * recorded); here only wording, ordering and the rows each table shows. No network, no DOM: `node --test` runs
 * lib/bench-trace.test.ts.
 */

// ── The shapes ──────────────────────────────────────────────────────────────────────────────────────────────────

/** The checks code's answer check refuses an attempt for, grouped by code from its reasons (`trace.refusal_checks`). */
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
/** The PO's intent as the graph's `read_intent` step read it (TC.36, ADR-106); each field null when unrecorded. */
export type TraceIntent = {
  /** what_if, docs, change, question. */
  kind: string | null;
  /** code (its rules read it, no model call) or model. */
  source: string | null;
  /** The model's: high, medium, low. */
  confidence: string | null;
  /** simulation or docs (code made the call), agent (the agent loop). */
  route: string | null;
  /** Why a code path went to the agent loop instead. */
  fallback: string | null;
  /** The model's read, in seconds. */
  seconds: number | null;
};
export type Trace = {
  /** Those that ran, in order, then those code refused (the run does not record where they fell). */
  calls: TraceCall[];
  /** Refused calls the run counts but does not name (a run before ADR-100). */
  unlisted_refused: number;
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
  /** The intent read first; absent or null: an older run, the router off, or a skill's turn. */
  intent?: TraceIntent | null;
};

export type AnswerAt = { session_id: number; question_id: string; answer_id: number; area: string };
export type RefusalRow = { check: RefusalCheck; attempts: number; answers: number; questions: AnswerAt[] };
/** What code's gates did to one model's answers (api/app/bench/results.py `CodeGates`), over the turns René had. */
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

// ── Wording ─────────────────────────────────────────────────────────────────────────────────────────────────────

export const REFUSAL_LABELS: Record<RefusalCheck, string> = {
  invented_figure: "invented figure",
  computing: "computing",
  link: "link",
  story_form: "story form",
  other: "other",
};

/** What each check refuses, in a line: the tooltip of its label. */
export const REFUSAL_HINTS: Record<RefusalCheck, string> = {
  invented_figure: "a figure no tool returned",
  computing: "a figure the model computed where the PO asked for a computation (code owns arithmetic)",
  link: "a ref no tool showed, outside the grammar, a link naming another key, or a section worded unlike its heading",
  story_form: "a drafted story written out again in the answer",
  other: "the answer's schema, or a reason code does not name",
};

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/** « ref=REQ-3, status=new »: a call's arguments as the model sent them, strings bare, anything else as JSON. */
export function argsText(args: Record<string, unknown>): string {
  return Object.entries(args)
    .map(([k, v]) => `${k}=${typeof v === "string" ? v : JSON.stringify(v)}`)
    .join(", ");
}

/** « ran · 8 rows », « empty », « failed », « refused by code »: what came of one call. */
export function outcomeText(call: TraceCall): string {
  switch (call.outcome) {
    case "ran":
      return call.rows === null ? "ran" : `ran · ${plural(call.rows, "row")}`;
    case "empty":
      return "empty";
    case "failed":
      return "failed";
    case "refused":
      return "refused by code";
  }
}

/** « invented figure, link »: the checks an attempt failed. */
export function checksText(checks: readonly RefusalCheck[]): string {
  return checks.map((c) => REFUSAL_LABELS[c]).join(", ");
}

/** How the answer got past code's check: first try, a retry, code's fallback, or unknown (an older run). */
export function attemptsLine(trace: Trace): string {
  if (!trace.attempts_recorded) return "answer attempts not recorded (a run before 2026-12-08)";
  if (trace.attempts.length === 0) return trace.fallback === null ? "no answer yet" : "passed code's check on the first attempt";
  if (trace.retried) return `attempt 1 refused (${checksText(trace.attempts[0].checks)}), the retry passed`;
  if (trace.fallback) return `both attempts refused (${checksText(trace.checks)}): code's answer replaced the model's`;
  return `${plural(trace.attempts.length, "attempt")} refused (${checksText(trace.checks)})`;
}

/** « what_if by code → simulation », « change by model (medium) → agent: low confidence »: the intent read, in a line. */
export function intentText(intent: TraceIntent): string {
  const by = intent.source === "model" && intent.confidence ? `model (${intent.confidence})` : (intent.source ?? "?");
  const route = intent.fallback ? `${intent.route ?? "agent"}: ${intent.fallback}` : (intent.route ?? "?");
  return `${intent.kind ?? "?"} by ${by} → ${route}`;
}

/** The folded trace, one line: « 3 calls · 1 refused by code · steered · attempt 1 refused (invented figure), the
 * retry passed ». */
export function traceSummary(trace: Trace): string {
  const ran = trace.calls.filter((c) => c.outcome !== "refused");
  const refused = trace.calls.length - ran.length + trace.unlisted_refused;
  const failed = ran.filter((c) => c.outcome === "failed").length;
  const parts = [ran.length ? plural(ran.length, "call") : "no tool"];
  if (trace.intent?.kind) parts.unshift(`read as ${trace.intent.kind}`);
  if (failed) parts.push(`${failed} failed`);
  if (refused) parts.push(`${refused} refused by code`);
  if (trace.steered) parts.push("steered");
  parts.push(attemptsLine(trace));
  if (trace.dropped_links.length) parts.push(`${plural(trace.dropped_links.length, "link")} dropped`);
  if (trace.reworded.length) parts.push(`${plural(trace.reworded.length, "link")} reworded`);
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

// ── Results: code's gates, per model ────────────────────────────────────────────────────────────────────────────

/** « 3 (8%) »: a count over a denominator; « 0 » alone; « — » with nothing to count over. */
export function share(n: number, of: number): string {
  if (of === 0) return "—";
  return n === 0 ? "0" : `${n} (${Math.round((n / of) * 100)}%)`;
}

export type GateRow = { key: string; label: string; hint: string; values: Record<string, string> };

/** The table of code's gates: one row per figure, one column per model (the keys of `gates`, in `models`' order). */
export function codeGateRows(models: readonly string[], gates: Record<string, CodeGates | undefined>): GateRow[] {
  const row = (key: string, label: string, hint: string, cell: (g: CodeGates) => string): GateRow => ({
    key,
    label,
    hint,
    values: Object.fromEntries(models.map((m) => [m, gates[m] ? cell(gates[m]) : "—"])),
  });
  return [
    row("answers", "answers read", "René's turns: not answered and running ones are out", (g) => String(g.answers)),
    row("calls", "tool calls that ran", "the model's calls and code's prefetches", (g) => `${g.calls}${g.by_code ? ` (${g.by_code} by code)` : ""}`),
    row("empty", "came back empty", "a call that found nothing", (g) => share(g.empty_calls, g.calls)),
    row("failed", "failed", "the tool answered an error", (g) => share(g.failed_calls, g.calls)),
    row(
      "refused_calls",
      "refused by code before running",
      "an unknown tool or invalid arguments; the model was told why and could try again",
      (g) => `${g.refused_calls}${g.refused_calls ? ` in ${plural(g.answers_with_refused_call, "answer")}` : ""}`,
    ),
    row("steered", "steered turns", "a what-if offered simulate_ranking alone in its first round", (g) => share(g.steered, g.answers)),
    row("recorded", "attempts recorded", "answers whose run records its refused attempts (runs since 2026-12-08)", (g) => `${g.recorded} of ${g.answers}`),
    row("retried", "retry passed", "the first attempt refused by code's check, the retry accepted", (g) => share(g.retried, g.recorded)),
    row("fallbacks", "both attempts refused", "code's answer replaced the model's (the fallback)", (g) => share(g.fallbacks, g.answers)),
    row("dropped", "links dropped", "answers with a link to an object the turn never read, removed by code", (g) => share(g.dropped_links, g.answers)),
    row("reworded", "links reworded", "answers with a section link's words mended by code", (g) => share(g.reworded, g.answers)),
  ];
}

export type RefusalCell = { attempts: number; answers: number; questions: AnswerAt[] };
export type RefusalTableRow = { check: RefusalCheck; label: string; hint: string; total: number; cells: Record<string, RefusalCell> };

/** Answer attempts refused per check: one row per check in code's order, zeros included, each model's attempts,
 * answers and the answers to open. */
export function refusalRows(models: readonly string[], gates: Record<string, CodeGates | undefined>): RefusalTableRow[] {
  return REFUSAL_CHECKS.map((check) => {
    const cells: Record<string, RefusalCell> = {};
    for (const m of models) {
      const found = gates[m]?.refusals.find((r) => r.check === check);
      cells[m] = { attempts: found?.attempts ?? 0, answers: found?.answers ?? 0, questions: found?.questions ?? [] };
    }
    const total = Object.values(cells).reduce((n, c) => n + c.attempts, 0);
    return { check, label: REFUSAL_LABELS[check], hint: REFUSAL_HINTS[check], total, cells };
  });
}

/** « 2 calls · 3 attempts · 1 fallback »: one model's gates in one area, in a cell; « clean » when code refused
 * nothing there. */
export function areaGateText(g: CodeGates | undefined): string {
  if (!g) return "—";
  const attempts = g.refusals.reduce((n, r) => n + r.attempts, 0);
  const parts = [];
  if (g.refused_calls) parts.push(`${plural(g.refused_calls, "call")} refused`);
  if (attempts) parts.push(`${plural(attempts, "attempt")} refused`);
  if (g.fallbacks) parts.push(plural(g.fallbacks, "fallback"));
  return parts.length ? parts.join(" · ") : "clean";
}
