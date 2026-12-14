/** The marked field's undo and redo (history.ts): steps, coalescing, the caret restored. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { COALESCE_MS, MAX_STEPS, record, redo, startHistory, undo } from "./history";

const at = (value: string) => ({ value, caret: value.length });

test("typing a word coalesces into one step; undo brings the text and the caret back", () => {
  let h = startHistory(at("Split"));
  h = record(h, at("Split by"), "insert", 0);
  h = record(h, at("Split by "), "insert", 100); // the space closes the word's step
  h = record(h, at("Split by t"), "insert", 200);
  h = record(h, at("Split by token"), "insert", 300);
  assert.equal(h.present.value, "Split by token");
  h = undo(h);
  assert.deepEqual(h.present, at("Split by "));
  h = undo(h);
  assert.deepEqual(h.present, at("Split"));
  assert.equal(undo(h), h, "nothing left to undo: the same history");
});

test("a typed space ends a step, a pause ends a step, a delete after typing is its own step", () => {
  let h = startHistory(at(""));
  h = record(h, at("one"), "insert", 0);
  h = record(h, at("one "), "insert", 50);
  h = record(h, at("one two"), "insert", 100);
  h = record(h, at("one two three"), "insert", 100 + COALESCE_MS);
  h = record(h, at("one two thre"), "delete", 100 + COALESCE_MS + 10);
  assert.deepEqual(
    [...h.past.map((s) => s.value), h.present.value],
    ["", "one ", "one two", "one two three", "one two thre"],
  );
});

test("redo walks forward again; a new edit after an undo drops the redo", () => {
  let h = startHistory(at("a"));
  h = record(h, { value: "a b", caret: 3 }, "other", 0);
  h = record(h, { value: "a b c", caret: 5 }, "other", 10);
  h = undo(undo(h));
  assert.equal(h.present.value, "a");
  h = redo(h);
  assert.deepEqual(h.present, { value: "a b", caret: 3 });
  h = record(h, at("a z"), "other", 20);
  assert.equal(redo(h), h, "the redo is gone");
});

test("the same text again moves only the caret; the past stays bounded", () => {
  let h = startHistory(at("abc"));
  h = record(h, { value: "abc", caret: 1 }, "other", 0);
  assert.deepEqual([h.past.length, h.present.caret], [0, 1]);
  for (let i = 0; i < MAX_STEPS + 20; i++) h = record(h, at(`v${i}`), "other", i);
  assert.equal(h.past.length, MAX_STEPS);
});
