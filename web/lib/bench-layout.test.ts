// The question workbench's layout as the browser keeps it (lib/bench-layout.ts, TC.17): a stored layout reads back
// field by field, folding a chat unfolds the other, both chats show or one at a time. `node --test` strips the types.
import assert from "node:assert/strict";
import { test } from "node:test";
import { DEFAULT_LAYOUT, parseLayout, toggleFold, toggleBoth } from "./bench-layout.ts";

const DEFAULT = { split: 0.55, stack: 0.5, questionsFolded: false, chatFolded: null, both: false, panel: 0.32 };

test("a stored layout reads back as written", () => {
  const layout = { split: 0.4, stack: 0.3, questionsFolded: true, chatFolded: "b", both: true, panel: 0.4 };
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
  const stored = { split: 2, stack: "half", questionsFolded: "yes", chatFolded: "c", both: "yes", panel: 0.9 };
  assert.deepEqual(parseLayout(JSON.stringify(stored)), {
    split: 0.75, // clamped to the max
    stack: 0.5, // unreadable: the default
    questionsFolded: false,
    chatFolded: null,
    both: false,
    panel: 0.5, // clamped to the max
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

test("one chat by default; both, then one again, leaves nothing folded and keeps the shares", () => {
  assert.equal(DEFAULT_LAYOUT.both, false);
  const both = toggleBoth({ ...DEFAULT_LAYOUT, stack: 0.3 });
  assert.equal(both.both, true);
  const one = toggleBoth(toggleFold(both, "a"));
  assert.deepEqual([one.both, one.chatFolded], [false, null]);
  assert.deepEqual(one, { ...DEFAULT_LAYOUT, stack: 0.3 });
});
