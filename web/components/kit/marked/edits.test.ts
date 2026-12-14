/** The marked field's edits (edits.ts): what each deleting key removes, and a span replaced. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { deletionSpan, splice } from "./edits";

const TEXT = "Split the quotas\nby token";

test("a character back and forward, a whole emoji or accent at once, nothing at the ends", () => {
  assert.deepEqual(deletionSpan(TEXT, 5, "deleteContentBackward"), { start: 4, end: 5 });
  assert.deepEqual(deletionSpan(TEXT, 5, "deleteContentForward"), { start: 5, end: 6 });
  assert.deepEqual(deletionSpan("a😀", 3, "deleteContentBackward"), { start: 1, end: 3 });
  assert.equal(deletionSpan(TEXT, 0, "deleteContentBackward"), null);
  assert.equal(deletionSpan(TEXT, TEXT.length, "deleteContentForward"), null);
});

test("a word back takes the spaces before the caret with it; a word forward, the spaces first", () => {
  assert.deepEqual(deletionSpan("Split the quotas", 10, "deleteWordBackward"), { start: 6, end: 10 });
  assert.deepEqual(deletionSpan("Split the quotas", 9, "deleteWordForward"), { start: 9, end: 16 });
});

test("a line back and forward stops at the line break", () => {
  assert.deepEqual(deletionSpan(TEXT, 20, "deleteSoftLineBackward"), { start: 17, end: 20 });
  assert.deepEqual(deletionSpan(TEXT, 3, "deleteHardLineForward"), { start: 3, end: 16 });
  assert.equal(deletionSpan(TEXT, 3, "insertText"), null, "not a deletion");
});

test("a span replaced: the new text and the caret after what was inserted", () => {
  assert.deepEqual(splice("Split the quotas", { start: 6, end: 9 }, "all"), { value: "Split all quotas", caret: 9 });
  assert.deepEqual(splice("ab", { start: 1, end: 1 }, ""), { value: "ab", caret: 1 });
});
