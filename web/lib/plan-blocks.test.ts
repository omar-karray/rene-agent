// Priorisation's stacked plan (lib/plan-blocks.ts): the folded blocks, read back defensively, and the headers' counts.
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

test("nothing stored, or anything unreadable, reads as both blocks open", () => {
  for (const raw of [null, "", "{", "[]", "null", "42", stored("bugs"), stored({ folded: "bugs" }), stored({})]) {
    assert.deepEqual(parsePlanBlocks(raw), DEFAULT_PLAN_BLOCKS, String(raw));
  }
});

test("a stored fold is kept, in page order, once, and an unknown block is dropped", () => {
  assert.deepEqual(parsePlanBlocks(stored({ folded: ["bugs"] })), { folded: ["bugs"] });
  assert.deepEqual(parsePlanBlocks(stored({ folded: ["bugs", "features", "bugs"] })), { folded: ["features", "bugs"] });
  // The old two-pane layout's pane ids (« plan ») mean nothing here.
  assert.deepEqual(parsePlanBlocks(stored({ folded: ["plan", 3, null] })), { folded: [] });
});

test("the old two-pane layout's value reads as both open", () => {
  assert.deepEqual(parsePlanBlocks(stored({ split: 0.7, collapsed: "bugs" })), DEFAULT_PLAN_BLOCKS);
});

test("folding one block leaves the other as it is; folding it again opens it", () => {
  const bugs = togglePlanBlock(DEFAULT_PLAN_BLOCKS, "bugs");
  assert.ok(isBlockFolded(bugs, "bugs"));
  assert.ok(!isBlockFolded(bugs, "features"));
  const both: PlanBlocksState = togglePlanBlock(bugs, "features");
  assert.deepEqual(both, { folded: ["features", "bugs"] });
  assert.deepEqual(togglePlanBlock(both, "bugs"), { folded: ["features"] });
  assert.deepEqual(parsePlanBlocks(stored(both)), both, "what is stored reads back the same");
});

test("the headers count the features, the bugs and the S1 among them", () => {
  const plan = { features: [{}, {}, {}], bugs: [{ now: true }, { now: false }, { now: true }] };
  assert.deepEqual(planBlockCounts(plan), { features: 3, bugs: 3, s1: 2 });
  assert.deepEqual(planBlockCounts({ features: [], bugs: [] }), { features: 0, bugs: 0, s1: 0 });
});
