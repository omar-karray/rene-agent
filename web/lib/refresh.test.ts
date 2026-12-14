// What a write refreshes (lib/refresh.ts), and the sync matrix (owner, 2026-12-14: « the panel, the pages and the chat
// read the same sources and show the same state at once »): every place a write is made × every view, each cell
// filled by the one table. `node --test` strips the types; no DOM, no network.
import assert from "node:assert/strict";
import { test } from "node:test";
import { changedKind } from "./heard.ts";
import { keysAfter, REFRESHES, staleAfter, VIEWS, type View, type WriteKind } from "./refresh.ts";

/** Every operation the change service knows (`api/app/changes/ops`), as the web names them. */
const OPERATIONS = [
  "rename", "merge", "move", "delete", "place", "reanalyse", "reprioritize", "create", "release", "exclude", "include",
  "create_theme", "merge_theme", "delete_theme", "edit_need", "split_need", "merge_needs", "add_need", "delete_need",
  "judge_need", "bug_status", "bug_severity", "reclassify",
] as const;

/** The operations that move a need (or a request's needs): what the Flux row, the panel and the chat cards show. */
const NEED_OPERATIONS = [
  "place", "create", "release", "merge", "move", "delete", "edit_need", "split_need", "merge_needs", "add_need",
  "delete_need", "judge_need", "exclude", "include", "reanalyse",
] as const;

/**
 * Where a write is made, and the kind it reaches the one table with. The stream's `after` carries the PO's own change
 * (wherever made), `changed` every other one (René's decision, a run's write, another person's), `notice` a run's end.
 */
const SOURCES: Record<string, (op: (typeof OPERATIONS)[number]) => WriteKind | null> = {
  "PO on a page (useApply / useUndo)": (op) => op,
  "PO in the chat (stream after)": (op) => op,
  "René's guided step or typed oui (stream changed)": (op) =>
    changedKind(JSON.stringify({ id: 1, type: "change.applied", actor: "rene", operation: op, refs: [] })),
  "a run's write (stream changed, actor pipeline)": (op) =>
    changedKind(JSON.stringify({ id: 2, type: "change.applied", actor: "pipeline", operation: op, refs: [] })),
  "an undo by anyone (stream changed)": (op) =>
    changedKind(JSON.stringify({ id: 3, type: "change.undone", actor: "rene", operation: op, refs: [] })),
};

/** The matrix's rows that must be filled for a need's operation: every screen that shows a need's place. */
const NEED_VIEWS: readonly View[] = ["flux", "feedbackPanel", "routesCard", "history", "requests", "themes", "plan", "home", "chat"];

test("every operation of the change service has its line in the table", () => {
  for (const op of OPERATIONS) assert.ok(op in REFRESHES, op);
  assert.ok("story" in REFRESHES);
  assert.ok("proposal" in REFRESHES);
});

test("the sync matrix: every source × every need operation refreshes every view that shows a need", () => {
  for (const [source, kindOf] of Object.entries(SOURCES)) {
    for (const op of NEED_OPERATIONS) {
      const kind = kindOf(op);
      assert.notEqual(kind, null, `${source} / ${op}`);
      const keys = keysAfter(kind as string);
      for (const view of NEED_VIEWS) {
        for (const head of VIEWS[view]) assert.ok(keys.has(head), `${source} / ${op} leaves ${view} (${head}) stale`);
      }
    }
  }
});

test("a need placed, moved or set aside refreshes the Flux row, the panel, its routes card and the chat cards", () => {
  for (const op of ["place", "create", "release"] as const) {
    assert.ok(staleAfter(op, ["feed", { status: "all" }]));
    assert.ok(staleAfter(op, ["feedback", 12]));
    assert.ok(staleAfter(op, ["feedback-routes", 12]));
    assert.ok(staleAfter(op, ["analysis-guided"]));
    assert.ok(staleAfter(op, ["request", 7]));
    assert.ok(staleAfter(op, ["requests"]));
  }
});

test("a story's write refreshes the stories, its request and the plan, not the Flux rows", () => {
  for (const key of [["stories"], ["story", 3], ["request", 7], ["requests"], ["plan"], ["home-since"]]) {
    assert.ok(staleAfter("story", key), String(key[0]));
  }
  assert.equal(staleAfter("story", ["feed", {}]), false);
  assert.equal(staleAfter("story", ["feedback-routes", 1]), false);
});

test("a rename refreshes every title, not the routes card (no title on it)", () => {
  assert.ok(staleAfter("rename", ["request", 7]));
  assert.ok(staleAfter("rename", ["feed", {}]));
  assert.ok(staleAfter("rename", ["stories"]));
  assert.equal(staleAfter("rename", ["feedback-routes", 1]), false);
});

test("a reprioritization refreshes the plan and the requests, not the Flux rows", () => {
  assert.ok(staleAfter("reprioritize", ["plan"]));
  assert.ok(staleAfter("reprioritize", ["request", 7]));
  assert.equal(staleAfter("reprioritize", ["feed", {}]), false);
});

test("an operation this web does not know yet refreshes every view", () => {
  const all = new Set(Object.values(VIEWS).flat());
  assert.deepEqual(keysAfter("teleport"), all);
  assert.deepEqual(keysAfter("proposal"), all);
});

test("the stream's changed event: a story's row, a change's operation, a change without one, anything else dropped", () => {
  assert.equal(changedKind(JSON.stringify({ id: 1, type: "story.drafted", actor: "rene", refs: ["REQ-3"] })), "story");
  assert.equal(changedKind(JSON.stringify({ id: 1, type: "change.applied", operation: "place", refs: [] })), "place");
  assert.equal(changedKind(JSON.stringify({ id: 1, type: "change.undone", refs: [] })), "proposal");
  assert.equal(changedKind(JSON.stringify({ id: 1, type: "run.ended", refs: [] })), null);
  assert.equal(changedKind("not json"), null);
  assert.equal(changedKind("null"), null);
});
