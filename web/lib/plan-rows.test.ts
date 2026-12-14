// The plan as rows (lib/plan-rows.ts): a what-if's after order with its move chips, the groups and their cut line.
// `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { BudgetView, FeatureItem, MoveView } from "./plan.ts";
import { budgetShare, moveChip, planGroups, planRows, staleRows } from "./plan-rows.ts";

type Category = "must" | "should" | "could" | "wont";

/** A feature with only what the rows read; the rest is cast away. */
function feature(id: number, category: Category, extra: Partial<FeatureItem> = {}): FeatureItem {
  return {
    position: id,
    request_id: id,
    key: `REQ-${id}`,
    moscow: { proposed: category, category },
    judged_on_current_needs: true,
    ...extra,
  } as unknown as FeatureItem;
}

function move(id: number, before: number | null, after: number | null, from: Category, to: Category | null): MoveView {
  return {
    request_id: id,
    key: `REQ-${id}`,
    title: "t",
    before_position: before,
    after_position: after,
    before_category: before === null ? null : from,
    after_category: to,
  };
}

const PLAN = [feature(1, "must"), feature(2, "must"), feature(3, "must"), feature(4, "should"), feature(5, "wont")];
const budgets: BudgetView[] = [
  { category: "must", points: 55, committed_cumulative: 55, limit: 58 },
  { category: "should", points: 21, committed_cumulative: 76, limit: 77 },
];
const ids = (rows: { item: FeatureItem }[]) => rows.map((r) => r.item.request_id);

test("with no what-if the rows keep the plan's order, place and category, with no chip", () => {
  const rows = planRows(PLAN, new Map());
  assert.deepEqual(ids(rows), [1, 2, 3, 4, 5]);
  assert.ok(rows.every((r) => r.move === null && r.position === r.item.position));
});

test("a what-if stands the rows in their after order, each moved row with its « 4 → 2 » chip", () => {
  // Board 3: REQ-4 goes up to 2, REQ-2 down to 3, REQ-3 down to 4 (into Should).
  const moves = new Map([
    [4, move(4, 4, 2, "should", "must")],
    [2, move(2, 2, 3, "must", "must")],
    [3, move(3, 3, 4, "must", "should")],
  ]);
  const rows = planRows(PLAN, moves);
  assert.deepEqual(ids(rows), [1, 4, 2, 3, 5]);
  assert.deepEqual(
    rows.map((r) => [r.position, r.category, r.move && [r.move.from, r.move.to, r.move.kind]]),
    [
      [1, "must", null],
      [2, "must", [4, 2, "up"]],
      [3, "must", [2, 3, "down"]],
      [4, "should", [3, 4, "down"]],
      [5, "wont", null],
    ],
  );
});

test("a row the what-if takes out of the plan goes last, out of the horizon, with an open chip", () => {
  const rows = planRows(PLAN, new Map([[1, move(1, 1, null, "must", null)]]));
  assert.deepEqual(ids(rows), [2, 3, 4, 5, 1]);
  const out = rows[4];
  assert.deepEqual([out.position, out.category, out.move], [null, "wont", { from: 1, to: null, kind: "out" }]);
});

test("a request entering the plan has no chip: it has no row now", () => {
  assert.equal(moveChip(move(9, null, 2, "must", "must")), null);
  assert.deepEqual(moveChip(move(2, 2, 2, "must", "should")), { from: 2, to: 2, kind: "category" });
});

test("the groups cut consecutive runs of one category, with their budget; « Pas cet horizon » has none", () => {
  const groups = planGroups(planRows(PLAN, new Map()), 2, budgets);
  assert.deepEqual(
    groups.map((g) => [g.category, ids(g.rows), g.budget?.limit ?? null]),
    [
      ["must", [1, 2, 3], 58],
      ["should", [4], 77],
      ["wont", [5], null],
    ],
  );
  // A pinned Could at the top opens the plan as its own group, before the Must: the API's order is never sorted.
  const pinned = planGroups(planRows([feature(7, "could", { position: 0 }), ...PLAN.slice(0, 2)], new Map()), 0, budgets);
  assert.deepEqual(pinned.map((g) => g.category), ["could", "must"]);
});

test("the next-sprint line is drawn after the cut_line-th row, in its group, and never under the last row", () => {
  const at = (cut: number) =>
    planGroups(planRows(PLAN, new Map()), cut, budgets).map((g) => [g.category, g.cutAfter]);
  assert.deepEqual(at(2), [
    ["must", 1],
    ["should", null],
    ["wont", null],
  ]);
  assert.deepEqual(at(4), [
    ["must", null],
    ["should", 0],
    ["wont", null],
  ]);
  assert.ok(at(0).every(([, cut]) => cut === null), "no line when nothing fits");
  assert.ok(at(5).every(([, cut]) => cut === null), "no line when everything fits");
});

test("a budget's bar is its points over its limit, held in [0, 1]", () => {
  assert.equal(budgetShare({ points: 29, limit: 58 }), 0.5);
  assert.equal(budgetShare({ points: 70, limit: 58 }), 1);
  assert.equal(budgetShare({ points: 3, limit: 0 }), 0);
});

test("« 13 à revoir » keeps only the rows judged before the latest feedback", () => {
  const rows = planRows([feature(1, "must"), feature(2, "must", { judged_on_current_needs: false })], new Map());
  assert.deepEqual(ids(staleRows(rows)), [2]);
});
