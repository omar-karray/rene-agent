/**
 * René's words in Results (console English, ADR-025): his gates, code's gates and the tools each side ran, as the old
 * Results tab said them. Kept beside his renderer, not in the bench's dictionary: the bench core knows nothing of René
 * (ADR-120).
 */
const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en")} ${n === 1 ? one : many}`;

export const RESULTS = {
  none: "none",
  clean: "clean",
  callsRefused: (n: number) => `${plural(n, "call")} refused`,
  attemptsRefused: (n: number) => `${plural(n, "attempt")} refused`,
  fallbacks: (n: number) => plural(n, "fallback"),
  gates: {
    title: "Gates",
    hint: "The eval's gates, on each model's answered turns of the whole pass.",
    gate: "Gate",
  },
  codeGates: {
    title: "Code's gates",
    hint: "What code refused or mended on the way to each model's answers, over the turns René had. Each answer's trace in the workbench shows the calls and the reasons.",
    calls: "Tool calls and answers",
    perModel: "Per model",
    refusals: "Answer attempts refused by code's check: attempts (answers)",
    check: "Check",
    list: (model: string, label: string, n: number) => `${model}, ${label}: list the ${plural(n, "answer")}`,
    listed: (model: string, label: string, n: number) => `${model} · ${label}: ${plural(n, "answer")}`,
    close: "close",
    perArea: "Per area: what code refused there",
    area: "Area",
  },
  tools: {
    title: "Tools and code's gates",
    tool: "Tool",
    none: "No tool call on either side.",
    routes: "routes the intent took",
    intentFallbacks: "intent fell back to the agent",
    refusedPerCheck: "answers refused per check",
    refusedCalls: "calls refused by code",
    retries: "retries passed · fallbacks · steered",
    retriesCell: (retried: number, fallbacks: number, steered: number) => `${retried} · ${fallbacks} · ${steered}`,
  },
  trace: {
    trace: "trace",
    scoreChecks: "Score's checks",
    notScored: "Not scored yet: score the session to see them.",
    nothing: "Nothing for code to check.",
    loading: "reading the trace…",
    failed: "the trace could not be read",
    notChecked: "not checked",
    ok: "ok",
    failedCheck: "failed",
  },
} as const;
