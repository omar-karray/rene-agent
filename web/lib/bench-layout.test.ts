// The question workbench's layout as the browser keeps it (lib/bench-layout.ts, TC.17): a stored layout reads back
// field by field, folding a chat unfolds the other, chat B shows or hides. `node --test` strips the types.
import assert from "node:assert/strict";
import { test } from "node:test";
import { DEFAULT_LAYOUT, parseLayout, toggleFold, togglePaneB } from "./bench-layout.ts";

const DEFAULT = { split: 0.55, stack: 0.5, questionsFolded: false, chatFolded: null, paneB: true };

test("a stored layout reads back as written", () => {
  const layout = { split: 0.4, stack: 0.3, questionsFolded: true, chatFolded: "b", paneB: false };
  assert.deepEqual(parseLayout(JSON.stringify(layout)), layout);
  assert.deepEqual(parseLayout(null), DEFAULT);
  assert.deepEqual(DEFAULT_LAYOUT, DEFAULT);
});

for (const stored of ["", "{", "[]", "null", "42", '"layout"']) {
  test(`anything that is not a layout is the default: ${JSON.stringify(stored)}`, () => {
    assert.deepEqual(parseLayout(stored), DEFAULT);
  });
}

test("each field falls back on its own", () => {
  const stored = { split: 2, stack: "half", questionsFolded: "yes", chatFolded: "c", paneB: "no" };
  assert.deepEqual(parseLayout(JSON.stringify(stored)), {
    split: 0.75, // clamped to the max
    stack: 0.5, // unreadable: the default
    questionsFolded: false,
    chatFolded: null,
    paneB: true,
  });
  assert.equal(parseLayout(JSON.stringify({ split: -1 })).split, 0.25);
});

test("folding a chat unfolds the other, and the questions fold on their own", () => {
  const foldedA = toggleFold(DEFAULT_LAYOUT, "a");
  assert.equal(foldedA.chatFolded, "a");
  assert.equal(toggleFold(foldedA, "b").chatFolded, "b"); // A comes back
  assert.equal(toggleFold(foldedA, "a").chatFolded, null);
  const both = toggleFold(foldedA, "questions");
  assert.deepEqual([both.questionsFolded, both.chatFolded], [true, "a"]);
});

test("hiding chat B leaves nothing folded; showing it again keeps the shares", () => {
  const hidden = togglePaneB(toggleFold({ ...DEFAULT_LAYOUT, stack: 0.3 }, "a"));
  assert.deepEqual([hidden.paneB, hidden.chatFolded], [false, null]);
  assert.deepEqual(togglePaneB(hidden), { ...DEFAULT_LAYOUT, stack: 0.3 });
});
