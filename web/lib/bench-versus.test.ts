// « Results », the comparison (lib/bench-versus.ts, TC.34 part 8, ADR-120): the sides' colours, the difference in
// words, the chart's rows, what changed, the picker (a side is a session). `node --test` strips the types; no network,
// no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  changedIn,
  chartRows,
  diffLine,
  groupDiff,
  parseSide,
  rate,
  sessionsOf,
  sideColors,
  sideVerdicts,
  tallyLine,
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
const cell = (session: number, question: string, verdict: Cell["verdict"], grade: number | null = null): Cell => ({
  session_id: session,
  set_id: "qs-1",
  question_id: question,
  answer_id: session * 100,
  model: "local:gemma",
  verdict,
  not_answered: null,
  reasons: [],
  grade,
  comment: null,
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

function versus(): Versus {
  const moved = question("q02", cell(1, "q02", "pass", 5), cell(2, "q02", "fail", 1), "A pass / B fail");
  const same = question("q01", cell(1, "q01", "pass"), cell(2, "q01", "pass"), null);
  const empty: Group = { name: "wiki", a: tally(0, 0, 0, 1), b: tally(1, 0, 0), questions: [], changed: [] };
  const group: Group = { name: "comptages", a: tally(2, 0, 0), b: tally(1, 0, 1), questions: [same, moved], changed: [moved.key] };
  return {
    mode: "sessions",
    line: "gemma-4-26b-a4b-3f9a against mistral-medium-2604-a1c2",
    sides: [
      { key: "a", label: "gemma-4-26b-a4b-3f9a", description: "tools v1", models: ["local:gemma"], provider: "local", variants: ["v1"], sessions: [1] },
      { key: "b", label: "mistral-medium-2604-a1c2", description: null, models: ["mistral:medium"], provider: "mistral", variants: [], sessions: [2] },
    ],
    group_by: "area",
    totals: { a: tally(2, 0, 0, 1), b: tally(2, 0, 1) },
    diff: { passed: 0, partial: 0, failed: 1, not_answered: -1 },
    groups: [group, empty],
    changed: [moved],
    target: {},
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

test("a side is a session id; a deck is refused (a session is one model)", () => {
  assert.equal(parseSide(" #138 "), 138);
  assert.equal(parseSide("138"), 138);
  assert.equal(parseSide("138:a"), null);
  assert.equal(parseSide("gemma"), null);
});

test("model against model follows the top selection; two runs asks nothing until both sides are compared", () => {
  assert.deepEqual(versusArgs("models", null, { a: 1, b: 2 }), { sessions: null });
  assert.deepEqual(versusArgs("models", [], null), { sessions: null });
  assert.deepEqual(versusArgs("models", [12, 14], null), { sessions: [12, 14] });
  assert.equal(versusArgs("runs", [12, 14], null), null);
  assert.deepEqual(versusArgs("runs", [12, 14], { a: 138, b: 139 }), { a: 138, b: 139 });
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
