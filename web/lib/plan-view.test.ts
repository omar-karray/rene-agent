// Priorisation's layout (lib/plan-view.ts): the table by default, the PO's choice read back defensively.
import assert from "node:assert/strict";
import { test } from "node:test";
import { DEFAULT_PLAN_LAYOUT, parsePlanLayout, PLAN_VIEW_KEY } from "./plan-view.ts";

test("the table is the default; a stored choice reads back; anything else falls back to the table", () => {
  assert.equal(DEFAULT_PLAN_LAYOUT, "table");
  assert.equal(PLAN_VIEW_KEY, "po-copilot.plan-view.v1");
  assert.equal(parsePlanLayout(null), "table");
  assert.equal(parsePlanLayout(JSON.stringify("cards")), "cards");
  assert.equal(parsePlanLayout(JSON.stringify("table")), "table");
  assert.equal(parsePlanLayout(JSON.stringify("board")), "table");
  assert.equal(parsePlanLayout("{broken"), "table");
});
