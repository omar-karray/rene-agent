// The question workbench's layout and conversation switch as the browser keeps them
// (app/console/questions/bench-layout.ts, TC.17): a stored layout reads back field by field, folding a chat unfolds
// the other, the switch reads « conversation » or falls back to « alone ». `node --test` strips the types.
import assert from "node:assert/strict";
import { test } from "node:test";
import { DEFAULT_LAYOUT, parseLayout, parseMode, toggleFold } from "../app/console/questions/bench-layout.ts";

const DEFAULT = { split: 0.55, stack: 0.5, questionsFolded: false, chatFolded: null };

test("a stored layout reads back as written", () => {
  const layout = { split: 0.4, stack: 0.3, questionsFolded: true, chatFolded: "b" };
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
  const stored = { split: 2, stack: "half", questionsFolded: "yes", chatFolded: "c" };
  assert.deepEqual(parseLayout(JSON.stringify(stored)), {
    split: 0.75, // clamped to the max
    stack: 0.5, // unreadable: the default
    questionsFolded: false,
    chatFolded: null,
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

for (const [stored, mode] of [
  ['"conversation"', "conversation"],
  ['"alone"', "alone"],
  [null, "alone"],
  ["{", "alone"],
  ['"x"', "alone"],
] as const) {
  test(`the conversation switch reads back or is off: ${JSON.stringify(stored)}`, () => {
    assert.equal(parseMode(stored), mode);
  });
}
