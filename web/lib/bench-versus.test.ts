// « Results », the comparison (lib/bench-versus.ts, TC.34 part 8, ADR-120): the sides' colours, the difference in
// words, the chart's rows, what changed, the picker (a side is a session). `node --test` strips the types; no network,
// no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  MAX_SIDES,
  againstA,
  addToSlots,
  answeredKeys,
  againstBase,
  changedIn,
  chartRows,
  diffLine,
  filled,
  groupDiff,
  keysOf,
  parseSide,
  rate,
  rekey,
  removeFromSlots,
  sessionsOf,
  sideColors,
  sideVerdicts,
  slotColors,
  tableRows,
  tallyLine,
  verdictsLine,
  versusArgs,
  type Cell,
  type Group,
  type SideKey,
  type SideTally,
  type Slots,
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
    rows.map((r) => [r.name, r.values.a, r.values.b]),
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
  assert.deepEqual(versusArgs("runs", [12, 14], { a: 138, b: 139 }), { sides: [138, 139], keys: ["a", "b"] });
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

// ── Two to four sessions (owner, 2026-12-11: « up to 4 sessions in comparison ») ─────────────────────────────────

function four(): Versus {
  const v = versus();
  const q = (label: string, verdicts: Partial<Record<SideKey, Cell["verdict"]>>, group = "comptages"): VersusQuestion => ({
    key: `golden:x:${label}`,
    label,
    text: "Question ?",
    group,
    change: null,
    ...Object.fromEntries(Object.entries(verdicts).map(([k, verdict], i) => [k, cell(i + 1, label, verdict ?? null)])),
  });
  const same = q("q01", { a: "pass", b: "pass", c: "pass", d: "pass" });
  const drop = q("q02", { a: "pass", b: "pass", c: "fail", d: "partial" });
  const gain = q("q03", { a: "fail", b: "pass", c: "fail", d: "fail" });
  const g: Group = { name: "comptages", a: tally(1, 0, 1), b: tally(3, 0, 0), c: tally(1, 0, 2), d: tally(1, 1, 1), questions: [same, gain, drop], changed: [gain.key, drop.key] };
  return {
    ...v,
    sides: (["a", "b", "c", "d"] as const).map((key, i) => ({ ...v.sides[0], key, label: `session-${key}`, sessions: [i + 1] })),
    totals: { a: tally(1, 0, 1), b: tally(3, 0, 0), c: tally(1, 0, 2), d: tally(1, 1, 1) },
    diffs: {
      b: { passed: 2, partial: 0, failed: -1, not_answered: 0 },
      c: { passed: 0, partial: 0, failed: 1, not_answered: 0 },
      d: { passed: 0, partial: 1, failed: 0, not_answered: 0 },
    },
    groups: [g],
    changed: [drop, gain], // the API's order: a drop against A first
    target: {},
  };
}

test("a comparison holds two to four sides, in slot order", () => {
  assert.deepEqual(keysOf(versus()), ["a", "b"]);
  assert.deepEqual(keysOf(four()), ["a", "b", "c", "d"]);
  assert.equal(MAX_SIDES, 4);
});

test("a session keeps its slot's colour: removing one never repaints the others", () => {
  assert.deepEqual(slotColors(["a", "b", "c", "d"]), { a: "slot-a", b: "slot-b", c: "slot-c", d: "slot-d" });
  assert.deepEqual(slotColors(["a", "c", "d"]), { a: "slot-a", c: "slot-c", d: "slot-d" });
  let slots: Slots = {};
  for (const id of [11, 12, 13, 14]) slots = addToSlots(slots, id).slots;
  assert.deepEqual(slots, { a: 11, b: 12, c: 13, d: 14 });
  const less = removeFromSlots(slots, "b");
  assert.deepEqual(less, { a: 11, c: 13, d: 14 });
  assert.deepEqual(slotColors(filled(less)), { a: "slot-a", c: "slot-c", d: "slot-d" });
  // a new session takes the first free slot, never shifts the others
  assert.deepEqual(addToSlots(less, 15).slots, { a: 11, b: 15, c: 13, d: 14 });
});

test("a fifth session is refused, a session already in is kept once", () => {
  let slots: Slots = {};
  for (const id of [11, 12, 13, 14]) slots = addToSlots(slots, id).slots;
  const fifth = addToSlots(slots, 15);
  assert.equal(fifth.refused, true);
  assert.deepEqual(fifth.slots, slots);
  const again = addToSlots({ a: 11 }, 11);
  assert.equal(again.refused, false);
  assert.deepEqual(again.slots, { a: 11 });
});

test("sessions mode asks nothing under two sessions; two to four go packed as `sides`, re-keyed to their slots", () => {
  assert.equal(versusArgs("runs", null, { a: 7 }), null);
  assert.deepEqual(versusArgs("runs", null, { a: 7, c: 9 }), { sides: [7, 9], keys: ["a", "c"] });
  assert.deepEqual(versusArgs("runs", null, { a: 7, b: 8, c: 9 }), { sides: [7, 8, 9], keys: ["a", "b", "c"] });
  assert.deepEqual(versusArgs("runs", null, { a: 7, b: 8, c: 9, d: 10 }), { sides: [7, 8, 9, 10], keys: ["a", "b", "c", "d"] });
  const v = rekey(versus(), ["a", "c"]);
  assert.deepEqual(keysOf(v), ["a", "c"]);
  assert.equal(v.totals.c?.failed, 1);
  assert.equal(v.groups[0].c?.failed, 1);
  assert.equal(v.groups[0].questions[1].c?.verdict, "fail");
  assert.equal(v.totals.b, undefined);
  assert.deepEqual(v.diffs, { c: versus().diff }); // B's diff from a two-side answer: the slot it sits in
  assert.equal(v.diff, undefined);
});

const withoutD = <T extends object>(x: T): T => Object.fromEntries(Object.entries(x).filter(([k]) => k !== "d")) as T;

test("a gap in the slots (A, C, D): sent packed, the answer's a, b, c moved back to A, C, D", () => {
  const packed = four();
  const three: Versus = {
    ...packed,
    sides: packed.sides.slice(0, 3),
    totals: { a: packed.totals.a, b: packed.totals.b, c: packed.totals.c },
    diffs: { b: { passed: 2, partial: 0, failed: -1, not_answered: 0 }, c: { passed: 0, partial: 0, failed: 1, not_answered: 0 } },
    groups: packed.groups.map((g) => ({ ...withoutD(g), questions: g.questions.map(withoutD) })),
    changed: [],
  };
  const args = versusArgs("runs", null, { a: 7, c: 9, d: 10 });
  assert.deepEqual(args, { sides: [7, 9, 10], keys: ["a", "c", "d"] });
  const v = rekey(three, ["a", "c", "d"]);
  assert.deepEqual(keysOf(v), ["a", "c", "d"]);
  assert.equal("b" in v.totals, false); // an absent slot is no key
  assert.deepEqual(v.totals.d, packed.totals.c);
  assert.equal(v.groups[0].questions[2].d?.verdict, "fail");
  assert.deepEqual(againstA(v), [
    { side: "c", line: "+2 pass, −1 fail" },
    { side: "d", line: "+1 fail" },
  ]);
});

test("against A over the comparison is the API's count (diffs), not the totals' subtraction", () => {
  const v = { ...four(), diffs: { b: { passed: 5, partial: 0, failed: 0, not_answered: 0 } } };
  assert.deepEqual(againstA(v), [
    { side: "b", line: "+5 pass" },
    { side: "c", line: "—" },
    { side: "d", line: "—" },
  ]);
  // an older two-side answer: its diff is B's
  assert.deepEqual(againstA(versus()), [{ side: "b", line: "+1 fail, −1 not answered" }]);
});

test("each side reads against the baseline, the first slot", () => {
  const v = four();
  assert.deepEqual(
    againstBase(v.totals, keysOf(v)).map(({ side, line }) => [side, line]),
    [
      ["b", "+2 pass, −1 fail"],
      ["c", "+1 fail"],
      ["d", "+1 partial"],
    ],
  );
  assert.deepEqual(againstBase(v.totals, ["c", "d"]).map(({ side, line }) => [side, line]), [["d", "+1 partial, −1 fail"]]);
});

test("the chart's rows and the table view carry every side, four at most", () => {
  const v = four();
  const rows = chartRows(v);
  assert.deepEqual(rows[0].values, { a: 50, b: 100, c: 33.3, d: 33.3 });
  const table = tableRows(v);
  assert.equal(table.length, 1);
  assert.deepEqual(
    table[0].cells.map((c) => [c.side, c.tally, c.rate, c.against]),
    [
      ["a", "1 pass · 0 partial · 1 fail", "50%", null],
      ["b", "3 pass · 0 partial · 0 fail", "100%", "+2 pass, −1 fail"],
      ["c", "1 pass · 0 partial · 2 fail", "33%", "+1 fail"],
      ["d", "1 pass · 1 partial · 1 fail", "33%", "+1 partial"],
    ],
  );
  assert.equal(table[0].changed, 2);
});

test("the table reads « — » for a side that met none of the group's questions", () => {
  const v = four();
  const none = { passed: 0, partial: 0, failed: 0, not_answered: 0, judged: 0, pass_rate: null };
  const g = { ...v.groups[0], d: none };
  const row = tableRows({ ...v, groups: [g] })[0];
  const d = row.cells.find((c) => c.side === "d");
  assert.deepEqual([d?.tally, d?.rate, d?.against], ["—", "—", "—"]);
});

test("what moved is the API's: a group's changed keys pick its questions", () => {
  const v = four();
  const g = { ...v.groups[0], changed: ["golden:x:q02"] };
  assert.deepEqual(changedIn(g).map((q) => q.label), ["q02"]);
  assert.equal(verdictsLine(changedIn(g)[0], keysOf(v)), "A pass / B pass / C fail / D partial");
  assert.equal(tableRows({ ...v, groups: [g] })[0].changed, 1);
});

test("a side with no session is no side: one model in the selection draws one", () => {
  const v = versus();
  assert.deepEqual(answeredKeys(v), ["a", "b"]);
  const one = { ...v, sides: [v.sides[0], { ...v.sides[1], label: "no second model", sessions: [] }] };
  assert.deepEqual(answeredKeys(one), ["a"]);
});

test("sessions of different sets: a side with nothing in a group is no difference there", () => {
  const none = { passed: 0, partial: 0, failed: 0, not_answered: 0, judged: 0, pass_rate: null };
  assert.deepEqual(againstBase({ a: tally(1, 0, 0), b: none }, ["a", "b"]), [{ side: "b", line: "—" }]);
});
