/** René's trace renderer on a fake trace: the pure wording, then the calls and attempts as the panel draws them. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { Followed } from "@/components/bench/api";
import { answer, score } from "@/components/bench/fixtures";
import { ReneAnswerFacts, ReneTrace } from "./trace";
import { asFacts, asTrace, attemptsLine, factsLine, intentText, traceSummary, type Trace } from "./trace-model";

function trace(more: Partial<Trace> = {}): Trace {
  return {
    calls: [
      { name: "get_themes", args: { limit: 5 }, outcome: "ran", rows: 8, detail: null, ms: 12, by_code: true },
      { name: "get_requests", args: { ref: "REQ-3" }, outcome: "empty", rows: 0, detail: null, ms: 7, by_code: false },
      { name: "get_feedback", args: { id: 9 }, outcome: "failed", rows: null, detail: "Retour introuvable", ms: 3, by_code: false },
      { name: "simulate", args: {}, outcome: "refused", rows: null, detail: "Outil non proposé à ce tour", ms: null, by_code: false },
    ],
    unlisted_refused: 0,
    intent: { kind: "what_if", source: "code", confidence: null, route: "simulation", fallback: null, seconds: 0.4 },
    steered: "simulate_plan",
    rounds: 2,
    attempts_recorded: true,
    attempts: [{ attempt: 1, checks: ["link"], reason: "Lien [TH-99] jamais lu" }],
    fallback: false,
    clarified: false,
    dropped_links: ["TH-99"],
    reworded: [],
    retried: true,
    checks: ["link"],
    ...more,
  };
}

const followed = (raw: Record<string, unknown> | null): Followed => ({
  answer: answer(101, "q01", "Le thème 72 compte 16 retours."),
  score: score(101, "q01", "pass"),
  trace: raw,
  run: null,
  prompts: {},
});

test("the summary line counts calls, failures and refusals, and says how the answer passed", () => {
  assert.equal(
    traceSummary(trace()),
    "read as what_if · 3 calls · 1 failed · 1 refused by code · steered · attempt 1 refused (link), the retry passed · 1 link dropped",
  );
  assert.equal(traceSummary(trace({ calls: [], intent: null, steered: null, attempts: [], retried: false, checks: [], dropped_links: [] })), "no tool · passed code's check on the first attempt");
});

test("each way an answer gets past code's check reads as its own line", () => {
  assert.equal(attemptsLine(trace({ attempts_recorded: false })), "answer attempts not recorded (a run before 2026-12-08)");
  assert.equal(attemptsLine(trace({ attempts: [], fallback: null })), "no answer yet");
  const both = trace({ retried: false, fallback: true, checks: ["invented_figure", "link"] });
  assert.equal(attemptsLine(both), "both attempts refused (invented figure, link): code's answer replaced the model's");
});

test("the intent says who read it and where it routed", () => {
  assert.equal(intentText(trace().intent!), "what_if by code → simulation");
  const low = { kind: "change", source: "model", confidence: "medium", route: null, fallback: "low confidence", seconds: null };
  assert.equal(intentText(low), "change by model (medium) → agent: low confidence");
});

test("the facts read only René's shape, and say nothing when nothing was counted", () => {
  assert.equal(factsLine(asFacts({ figures: [1, 2], cites: [0, 1], refused_by: ["link"] })!), "figures 1/2 · cites 0/1 · refused by code's check: link");
  assert.equal(factsLine(asFacts({ figures: [0, 0], cites: [0, 0], refused_by: [] })!), "");
  assert.equal(asFacts({ figures: "1/2" }), null);
  assert.equal(asFacts(undefined), null);
  assert.equal(asTrace({ steps: [] }), null);
  assert.equal(asTrace(null), null);
});

test("the trace draws each call with its outcome, the reasons in French, the refused attempt and the dropped link", () => {
  const html = renderToStaticMarkup(<ReneTrace followed={followed(trace() as unknown as Record<string, unknown>)} />);
  assert.match(html, /get_themes<\/code>/);
  assert.match(html, /\(limit=5\)/);
  assert.match(html, /→ ran · 8 rows/);
  assert.match(html, /prefetch · by code/);
  assert.match(html, /→ empty/);
  assert.match(html, /class="text-bad">→ failed/);
  assert.match(html, /lang="fr">Retour introuvable/);
  assert.match(html, /→ refused by code/);
  assert.match(html, /Calls refused by code come after those that ran/);
  assert.match(html, /what_if by code → simulation/);
  assert.match(html, /Round 1 offered <code[^>]*>simulate_plan<\/code> alone/);
  assert.match(html, /Attempt 1 refused/);
  assert.match(html, /<abbr title="a ref no tool showed[^"]*"[^>]*>link<\/abbr>/);
  assert.match(html, /Attempt 1 refused \(link\), the retry passed\./);
  assert.match(html, /Links dropped by code[^<]*<code[^>]*>TH-99</);
});

test("a turn with no call, or no René trace, says so", () => {
  const none = trace({ calls: [], attempts: [], retried: false, checks: [], dropped_links: [], steered: null, intent: null });
  assert.match(renderToStaticMarkup(<ReneTrace followed={followed(none as unknown as Record<string, unknown>)} />), /No tool call/);
  assert.match(renderToStaticMarkup(<ReneTrace followed={followed(null)} />), /No trace: the turn never reached René\./);
});

test("an answer's facts sit in a line under it; nothing when code counted nothing", () => {
  const a = answer(102, "q02", "Je ne sais pas.");
  assert.match(renderToStaticMarkup(<ReneAnswerFacts answer={a} score={score(102, "q02", "fail")} />), />figures 1\/1 · cites 0\/1</);
  assert.equal(renderToStaticMarkup(<ReneAnswerFacts answer={a} score={null} />), "");
});
