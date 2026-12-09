// « Results », the comparison (lib/bench-versus.ts, TC.34 part 8): the sides' colours, the difference in words, the
// chart's rows, what changed, the tools per side, the picker. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { CodeGates } from "./bench-trace.ts";
import {
  changedIn,
  chartRows,
  diffLine,
  groupDiff,
  parseSide,
  rate,
  routesLine,
  sessionsOf,
  sideColors,
  sideVerdicts,
  tallyLine,
  toolCell,
  toolRows,
  verdictsLine,
  versusArgs,
  type Cell,
  type Group,
  type SideTally,
  type Versus,
  type VersusQuestion,
} from "./bench-versus.ts";

const tally = (passed: number, partial: number, failed: number, not_answered = 0): SideTally => {
  const judged = passed + partial + failed;
  return { passed, partial, failed, not_answered, judged, pass_rate: judged ? passed / judged : null };
};
const cell = (session: number, question: string, verdict: Cell["verdict"]): Cell => ({
  session_id: session,
  set_id: "qs-1",
  question_id: question,
  answer_id: session * 100,
  slot: "a",
  model: "local:gemma",
  verdict,
  not_answered: null,
  reasons: [],
});
const question = (label: string, a: Cell | null, b: Cell | null, change: string | null): VersusQuestion => ({
  key: `golden:x:${label}`,
  label,
  text: "Question ?",
  group: "comptages",
  a,
  b,
  change,
});
const GATES = {} as CodeGates;

function versus(): Versus {
  const moved = question("q02", cell(1, "q02", "pass"), cell(2, "q02", "fail"), "A pass / B fail");
  const same = question("q01", cell(1, "q01", "pass"), cell(2, "q01", "pass"), null);
  const empty: Group = { name: "wiki", a: tally(0, 0, 0, 1), b: tally(1, 0, 0), questions: [], changed: [] };
  const group: Group = { name: "comptages", a: tally(2, 0, 0), b: tally(1, 0, 1), questions: [same, moved], changed: [moved.key] };
  return {
    mode: "pass",
    line: "golden v3",
    sides: [
      { key: "a", label: "gemma", models: ["local:gemma"], provider: "local", sessions: [1], slot: null },
      { key: "b", label: "medium", models: ["mistral:medium"], provider: "mistral", sessions: [2], slot: null },
    ],
    group_by: "area",
    totals: { a: tally(2, 0, 0, 1), b: tally(2, 0, 1) },
    diff: { passed: 0, partial: 0, failed: 1, not_answered: -1 },
    groups: [group, empty],
    changed: [moved],
    tools: {
      a: { calls: [{ name: "get_object", ran: 3, by_code: 1, empty: 0, failed: 0, refused: 0 }], routes: {}, intent_fallbacks: 0, gates: GATES },
      b: {
        calls: [
          { name: "simulate_ranking", ran: 1, by_code: 0, empty: 0, failed: 0, refused: 2 },
          { name: "get_object", ran: 1, by_code: 0, empty: 1, failed: 0, refused: 0 },
        ],
        routes: { simulation: 1, agent: 4 },
        intent_fallbacks: 0,
        gates: GATES,
      },
    },
  };
}

test("each side wears its model's token, by provider; one provider takes both tokens in order", () => {
  assert.deepEqual(sideColors([{ provider: "local" }, { provider: "mistral" }]), { a: "model-1", b: "model-2" });
  assert.deepEqual(sideColors([{ provider: "mistral" }, { provider: "local" }]), { a: "model-2", b: "model-1" });
  assert.deepEqual(sideColors([{ provider: "local" }, { provider: "local" }]), { a: "model-1", b: "model-2" });
  assert.deepEqual(sideColors([{ provider: "mistral" }, { provider: null }]), { a: "model-1", b: "model-2" });
});

test("the difference reads side B against side A, the counts that moved only", () => {
  assert.equal(diffLine({ passed: 5, partial: 0, failed: -3, not_answered: 0 }), "+5 pass, −3 fail");
  assert.equal(diffLine({ passed: 0, partial: 0, failed: 0, not_answered: 0 }), "no difference");
  assert.equal(tallyLine(tally(8, 2, 1, 1)), "8 pass · 2 partial · 1 fail · 1 not answered");
  assert.equal(groupDiff(versus().groups[0]), "−1 pass, +1 fail");
});

test("the chart draws a pass rate per side and group, none where a side judged nothing", () => {
  const rows = chartRows(versus());
  assert.deepEqual(
    rows.map((r) => [r.name, r.a, r.b]),
    [
      ["comptages", 100, 50],
      ["wiki", null, 100],
    ],
  );
  assert.equal(rate(rows[0].group.b), "50%");
  assert.equal(rate(rows[1].group.a), "—");
  assert.deepEqual(
    changedIn(rows[0].group).map((q) => q.label),
    ["q02"],
  );
  assert.deepEqual(sessionsOf(rows[0].group), [1, 2]);
});

test("the tools read per side, the most used first", () => {
  const rows = toolRows(versus());
  assert.deepEqual(
    rows.map((r) => [r.name, r.total]),
    [
      ["get_object", 4],
      ["simulate_ranking", 3],
    ],
  );
  assert.equal(toolCell(rows[0].a), "3 ran · 1 by code");
  assert.equal(toolCell(rows[1].b), "1 ran · 2 refused");
  assert.equal(toolCell(rows[1].a), "—");
  assert.equal(routesLine(versus().tools.b.routes), "code's simulation 1 · the agent loop 4");
  assert.equal(routesLine({}), "no route recorded");
});

test("a side is a session id, with its deck if any", () => {
  assert.equal(parseSide(" #138:A "), "138:a");
  assert.equal(parseSide("138"), "138");
  assert.equal(parseSide("138:c"), null);
  assert.equal(parseSide("gemma"), null);
});

test("model against model follows the top selection; two runs asks nothing until both sides are compared", () => {
  assert.deepEqual(versusArgs("models", null, { a: "1", b: "2" }), { sessions: null });
  assert.deepEqual(versusArgs("models", [], null), { sessions: null });
  assert.deepEqual(versusArgs("models", [12, 14], null), { sessions: [12, 14] });
  assert.equal(versusArgs("runs", [12, 14], null), null);
  assert.deepEqual(versusArgs("runs", [12, 14], { a: "138:a", b: "138:b" }), { a: "138:a", b: "138:b" });
});

test("two sides' verdicts read side by side with their letters, never as a before and an after", () => {
  const moved = versus().changed[0];
  assert.deepEqual(sideVerdicts(moved), [
    { side: "a", verdict: "pass" },
    { side: "b", verdict: "fail" },
  ]);
  assert.equal(verdictsLine(moved), "A pass / B fail");
  assert.equal(verdictsLine({ ...moved, b: null }), "A pass / B —");
});
