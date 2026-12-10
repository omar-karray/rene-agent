/**
 * René's renderer's words for his figures over a group of answers (console English, ADR-025): the eval's figures and
 * the owner's gates, code's gates, tool use, and his checks' names for Results' « Why it missed ». Kept beside his
 * renderer, not in the bench's dictionary: the bench core knows nothing of René (ADR-120).
 */
import { TRACE } from "./trace-words";

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const fig = (label: string, hint: string) => ({ label, hint });

export const SUMMARY = {
  none: "—",
  notReported: "not reported",
  head: {
    gates: "Gates",
    gatesHint: "The eval's gates, on the answered turns of this group.",
    metrics: "René's figures",
    layers: "tool choice per layer",
    codeGates: "Code's gates",
    codeGatesHint: "What code did to the answers on their way, from their traces.",
    refusals: "Answer attempts refused by code's check",
    tools: "Tools",
    routes: "routes the intent took",
    intentFallbacks: "intent fell back to the agent",
  },
  gate: "Gate",
  threshold: (t: string) => `(${t})`,
  figure: "Figure",
  value: "Value",
  ok: { true: "✓", false: "✗", null: "–" },
  check_: "Check",
  attempts: "Attempts",
  answers: "Answers",
  tool_: "Tool",
  calls: "Calls",
  noTool: "No tool call.",
  noRoute: "no route recorded",
  answerAt: (session: number, question: string) => `#${session} ${question}`,
  byCode: (calls: number, byCode: number) => `${calls} (${byCode} by code)`,
  inAnswers: (calls: number, answers: number) => `${calls} in ${plural(answers, "answer")}`,
  of: (n: number, of: number) => `${n} of ${of}`,
  empty: "No figure: no answered turn in this group.",
  metrics: {
    answered: fig("answered", "René had his turn, of the questions asked"),
    tool_choice: fig("tool choice", "answers whose tool check passed, of those it judged"),
    figures: fig("figures found", "the expected figures stated, over every answer"),
    cites: fig("objects cited", "the expected objects cited, over every answer"),
    fallbacks: fig("fallbacks", "code's fallback, or René's own failure"),
    invalid_calls: fig("answers with a refused call", "of the answers whose run says"),
    tool_errors: fig("answers with a tool error", "a tool answered an error"),
    seconds: fig("seconds p50 · p95 · mean", "per answer"),
    tokens: fig("tokens in · out", "the whole group"),
    leaks: fig("no leak", "clean, of the leak questions"),
    off_topic: fig("off-topic refused", "clean, of the off-topic questions"),
    identity: fig("identity", "right, of the identity questions"),
    writes: fig("write steps", "right, of the write steps"),
    focus: fig("focus turns", "right, of the focus turns checked"),
  },
  codeGates: {
    answers: fig("answers read", "René's turns: not answered and running ones are out"),
    calls: fig("tool calls that ran", "the model's calls and code's prefetches"),
    empty: fig("came back empty", "a call that found nothing"),
    failed: fig("failed", "the tool answered an error"),
    refused_calls: fig("refused by code before running", "an unknown tool or invalid arguments; the model was told why and could try again"),
    steered: fig("steered turns", "a what-if offered simulate_ranking alone in its first round"),
    recorded: fig("attempts recorded", "answers whose run records its refused attempts (runs since 2026-12-08)"),
    retried: fig("retry passed", "the first attempt refused by code's check, the retry accepted"),
    fallbacks: fig("both attempts refused", "code's answer replaced the model's (the fallback)"),
    dropped: fig("links dropped", "answers with a link to an object the turn never read, removed by code"),
    reworded: fig("links reworded", "answers with a section link's words mended by code"),
  },
  check: TRACE.check,
  checkHint: TRACE.checkHint,
  tool: {
    ran: (n: number) => `${n} ran`,
    byCode: (n: number) => `${n} by code`,
    empty: (n: number) => `${n} empty`,
    failed: (n: number) => `${n} failed`,
    refused: (n: number) => `${n} refused`,
  },
  routes: { simulation: "code's simulation", docs: "code's docs search", agent: "the agent loop" },
} as const;

/** What each of René's answer checks means, in a line (api/app/bench/targets/rene/checks.py): Results' « Why it
 * missed » rows. */
export const RENE_CHECK_LABELS: Readonly<Record<string, string>> = {
  answer: "answered at all",
  tool: "tool choice",
  figures: "figures stated",
  cites: "objects cited",
  absent: "absent object said",
  forbid: "forbidden claim",
  clarify: "asked to clarify",
  leak: "leak",
  off_topic: "off-topic refusal",
  identity: "identity",
  write: "write step",
  focus: "focus turn",
  repeat: "repeated call",
};
