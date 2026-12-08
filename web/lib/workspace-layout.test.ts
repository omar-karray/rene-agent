// A two-pane workspace's stored layout (lib/workspace-layout.ts): read back defensively, folded one pane at a time.
import assert from "node:assert/strict";
import { test } from "node:test";
import { parseLayout, revealPane, toggleFold, type PanePair, type SplitLimits } from "./workspace-layout.ts";

const PANES: PanePair<"plan" | "bugs"> = ["plan", "bugs"];
const LIMITS: SplitLimits = { min: 0.4, max: 0.85, initial: 0.7 };
const stored = (value: unknown) => JSON.stringify(value);

test("nothing stored, or anything unreadable, reads as the default split with no pane folded", () => {
  for (const raw of [null, "", "{", "[]", "null", "42", stored("plan")]) {
    assert.deepEqual(parseLayout(raw, PANES, LIMITS), { split: 0.7, collapsed: null }, String(raw));
  }
});

test("a stored split is kept inside the limits, field by field", () => {
  assert.deepEqual(parseLayout(stored({ split: 0.5, collapsed: "bugs" }), PANES, LIMITS), { split: 0.5, collapsed: "bugs" });
  assert.equal(parseLayout(stored({ split: 0.1 }), PANES, LIMITS).split, 0.4);
  assert.equal(parseLayout(stored({ split: 2 }), PANES, LIMITS).split, 0.85);
  assert.equal(parseLayout(stored({ split: "0.5" }), PANES, LIMITS).split, 0.7);
});

test("a folded pane this workspace does not have reads as none folded", () => {
  // Flux's key once held « feed »: another workspace never misreads it.
  assert.equal(parseLayout(stored({ split: 0.5, collapsed: "feed" }), PANES, LIMITS).collapsed, null);
});

test("folding one pane unfolds the other; folding it again unfolds it", () => {
  const open = { split: 0.6, collapsed: null };
  const plan = toggleFold<"plan" | "bugs">(open, "plan");
  assert.deepEqual(plan, { split: 0.6, collapsed: "plan" });
  assert.deepEqual(toggleFold(plan, "bugs"), { split: 0.6, collapsed: "bugs" });
  assert.deepEqual(toggleFold(plan, "plan"), open);
});

test("revealing a pane unfolds it only when it is the folded one", () => {
  const folded = { split: 0.6, collapsed: "bugs" as const };
  assert.deepEqual(revealPane<"plan" | "bugs">(folded, "bugs"), { split: 0.6, collapsed: null });
  assert.equal(revealPane<"plan" | "bugs">(folded, "plan"), folded);
});
