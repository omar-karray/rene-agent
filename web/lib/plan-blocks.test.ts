// Priorisation's plan (lib/plan-blocks.ts): the folded groups, read back defensively, and the view bar's counts.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  DEFAULT_PLAN_BLOCKS,
  isBlockFolded,
  parsePlanBlocks,
  planBlockCounts,
  togglePlanBlock,
  type PlanBlocksState,
} from "./plan-blocks.ts";

const stored = (value: unknown) => JSON.stringify(value);

test("nothing stored, or anything unreadable, reads as the default folds", () => {
  for (const raw of [null, "", "{", "[]", "null", "42", stored("wont"), stored({ folded: "wont" }), stored({})]) {
    assert.deepEqual(parsePlanBlocks(raw), DEFAULT_PLAN_BLOCKS, String(raw));
  }
});

test("the plan opens with « Pas cet horizon », « Non classées » and « Sortis de la voie » folded, the rest open", () => {
  for (const id of ["wont", "unscored", "bugs_out"] as const) assert.ok(isBlockFolded(DEFAULT_PLAN_BLOCKS, id), id);
  for (const id of ["must", "should", "could"] as const) assert.ok(!isBlockFolded(DEFAULT_PLAN_BLOCKS, id), id);
  assert.ok(!isBlockFolded(DEFAULT_PLAN_BLOCKS, "cards_wont"), "the cards' « Pas cet horizon » column opens");
});

test("a stored fold is kept, in page order, once, and an unknown id is dropped", () => {
  assert.deepEqual(parsePlanBlocks(stored({ folded: ["could"] })), { folded: ["could"] });
  assert.deepEqual(parsePlanBlocks(stored({ folded: ["wont", "must", "wont"] })), { folded: ["must", "wont"] });
  // The stacked blocks' ids (v1: « features », « bugs ») mean nothing here.
  assert.deepEqual(parsePlanBlocks(stored({ folded: ["features", "bugs", 3, null] })), { folded: [] });
});

test("« Afficher » opens a folded group; folding it again closes it; the others stay as they are", () => {
  const open = togglePlanBlock(DEFAULT_PLAN_BLOCKS, "wont");
  assert.ok(!isBlockFolded(open, "wont"));
  assert.ok(isBlockFolded(open, "unscored"));
  const must: PlanBlocksState = togglePlanBlock(open, "must");
  assert.deepEqual(must, { folded: ["must", "unscored", "bugs_out"] });
  assert.deepEqual(togglePlanBlock(must, "wont"), { folded: ["must", "wont", "unscored", "bugs_out"] });
  assert.deepEqual(parsePlanBlocks(stored(must)), must, "what is stored reads back the same");
});

test("the view bar counts the features, the bugs, the S1 among them and the requests not ranked", () => {
  const plan = { features: [{}, {}, {}], bugs: [{ now: true }, { now: false }, { now: true }], unscored: [{}] };
  assert.deepEqual(planBlockCounts(plan), { features: 3, bugs: 3, s1: 2, unscored: 1 });
  assert.deepEqual(planBlockCounts({ features: [], bugs: [], unscored: [] }), {
    features: 0,
    bugs: 0,
    s1: 0,
    unscored: 0,
  });
});
