// An answer's trace and code's gates (lib/bench-trace.ts, TC.34a): the wording of a call and of the attempts, the
// folded line, and the rows of the Results tables. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  REFUSAL_CHECKS,
  areaGateText,
  argsText,
  attemptsLine,
  codeGateRows,
  codeStepped,
  intentText,
  outcomeText,
  refusalRows,
  share,
  traceSummary,
  type CodeGates,
  type Trace,
  type TraceCall,
} from "./bench-trace.ts";

function call(name: string, outcome: TraceCall["outcome"], extra: Partial<TraceCall> = {}): TraceCall {
  return { name, args: { ref: "REQ-3" }, outcome, rows: outcome === "ran" ? 4 : outcome === "empty" ? 0 : null, detail: null, ms: 30, by_code: false, ...extra };
}

function trace(extra: Partial<Trace> = {}): Trace {
  return {
    calls: [],
    unlisted_refused: 0,
    steered: null,
    rounds: 1,
    attempts_recorded: true,
    attempts: [],
    fallback: false,
    clarified: false,
    dropped_links: [],
    reworded: [],
    retried: false,
    checks: [],
    ...extra,
  };
}

function gates(extra: Partial<CodeGates> = {}): CodeGates {
  return {
    answers: 10,
    recorded: 8,
    calls: 20,
    by_code: 2,
    empty_calls: 5,
    failed_calls: 0,
    refused_calls: 3,
    answers_with_refused_call: 2,
    refusals: [
      { check: "invented_figure", attempts: 3, answers: 2, questions: [{ session_id: 137, question_id: "q03", answer_id: 9, area: "comptages" }] },
      { check: "link", attempts: 1, answers: 1, questions: [] },
    ],
    retried: 1,
    fallbacks: 1,
    steered: 0,
    dropped_links: 0,
    reworded: 0,
    ...extra,
  };
}

test("a call's arguments read as the model sent them, strings bare", () => {
  assert.equal(argsText({ ref: "REQ-3", limit: 10, status: ["new"] }), 'ref=REQ-3, limit=10, status=["new"]');
  assert.equal(argsText({}), "");
});

test("each outcome says what came of the call", () => {
  assert.equal(outcomeText(call("list_items", "ran")), "ran · 4 rows");
  assert.equal(outcomeText(call("get_object", "ran", { rows: 1 })), "ran · 1 row");
  assert.equal(outcomeText(call("get_object", "ran", { rows: null })), "ran");
  assert.equal(outcomeText(call("search", "empty")), "empty");
  assert.equal(outcomeText(call("get_ranking", "failed")), "failed");
  assert.equal(outcomeText(call("simulate_ranking", "refused")), "refused by code");
});

test("the attempts line tells first try, retry, fallback and an older run apart", () => {
  assert.equal(attemptsLine(trace()), "passed code's check on the first attempt");
  const first = { attempt: 1, checks: ["invented_figure" as const], reason: "chiffres absents" };
  assert.equal(attemptsLine(trace({ attempts: [first], retried: true, checks: ["invented_figure"] })), "attempt 1 refused (invented figure), the retry passed");
  const both = trace({ attempts: [first, { ...first, attempt: 2, checks: ["link"] }], fallback: true, checks: ["invented_figure", "link"] });
  assert.equal(attemptsLine(both), "both attempts refused (invented figure, link): code's answer replaced the model's");
  assert.equal(attemptsLine(trace({ attempts_recorded: false })), "answer attempts not recorded (a run before 2026-12-08)");
  assert.equal(attemptsLine(trace({ fallback: null })), "no answer yet");
});

test("the folded line counts the calls, what code refused, and how the answer passed", () => {
  const t = trace({
    calls: [call("get_object", "ran", { by_code: true }), call("get_ranking", "failed"), call("simulate_ranking", "refused")],
    unlisted_refused: 1,
    steered: "simulate_ranking",
    dropped_links: ["RUN-2"],
  });
  assert.equal(traceSummary(t), "2 calls · 1 failed · 2 refused by code · steered · passed code's check on the first attempt · 1 link dropped");
  assert.equal(traceSummary(trace()), "no tool · passed code's check on the first attempt");
  assert.ok(codeStepped(t));
  assert.ok(!codeStepped(trace({ calls: [call("get_object", "ran")] })));
});

test("the intent read first leads the folded line and says who read it and where the turn went", () => {
  const intent = { kind: "what_if", source: "code", confidence: null, route: "simulation", fallback: null, seconds: null };
  assert.equal(intentText(intent), "what_if by code → simulation");
  assert.equal(traceSummary(trace({ intent })), "read as what_if · no tool · passed code's check on the first attempt");
  const low = { ...intent, kind: "change", source: "model", confidence: "low", route: "agent", fallback: "low confidence" };
  assert.equal(intentText(low), "change by model (low) → agent: low confidence");
});

test("a share says its percent over what it counts; nothing to count over is a dash", () => {
  assert.equal(share(3, 12), "3 (25%)");
  assert.equal(share(0, 12), "0");
  assert.equal(share(0, 0), "—");
});

test("the gates table has a row per figure and a cell per model, a model with no gates a dash", () => {
  const rows = codeGateRows(["local:g", "mistral:m"], { "local:g": gates() });
  const byKey = Object.fromEntries(rows.map((r) => [r.key, r.values]));
  assert.equal(byKey.calls["local:g"], "20 (2 by code)");
  assert.equal(byKey.refused_calls["local:g"], "3 in 2 answers");
  assert.equal(byKey.recorded["local:g"], "8 of 10");
  assert.equal(byKey.retried["local:g"], "1 (13%)");
  assert.equal(byKey.fallbacks["local:g"], "1 (10%)");
  assert.equal(byKey.calls["mistral:m"], "—");
});

test("the refusals table lists every check in code's order, zeros included", () => {
  const rows = refusalRows(["local:g", "mistral:m"], { "local:g": gates(), "mistral:m": gates({ refusals: [] }) });
  assert.deepEqual(
    rows.map((r) => r.check),
    [...REFUSAL_CHECKS],
  );
  const figure = rows[0];
  assert.equal(figure.total, 3);
  assert.deepEqual(figure.cells["local:g"].questions.map((q) => q.question_id), ["q03"]);
  assert.equal(figure.cells["mistral:m"].attempts, 0);
  assert.equal(rows.find((r) => r.check === "computing")?.total, 0);
});

test("an area's cell sums what code refused there, or says clean", () => {
  assert.equal(areaGateText(gates()), "3 calls refused · 4 attempts refused · 1 fallback");
  assert.equal(areaGateText(gates({ refused_calls: 0, refusals: [], fallbacks: 0 })), "clean");
  assert.equal(areaGateText(undefined), "—");
});
