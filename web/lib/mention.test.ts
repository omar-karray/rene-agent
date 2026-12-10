// René's `@` picker as the composer reads it (lib/mention.ts): an `@` opens the picker at a line start or after a
// space, never inside a word (an e-mail address); picking replaces the whole word with the key and one space.
// `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { insertKey, mentionAt } from "./mention.ts";

const at = (text: string, caret?: number) => mentionAt(text, caret ?? text.length);

for (const [text, mention] of [
  ["@", { start: 0, end: 1, query: "" }],
  ["@req", { start: 0, end: 4, query: "req" }],
  ["compare @REQ-1", { start: 8, end: 14, query: "REQ-1" }],
  ["first line\n@thème", { start: 11, end: 17, query: "thème" }],
] as const) {
  test(`an @ at a line start or after a space opens a mention: ${JSON.stringify(text)}`, () => {
    assert.deepEqual(at(text), mention);
  });
}

for (const text of ["", "no mention", "write to po@cadenza.example", "@export done", "@@", "@" + "x".repeat(41)]) {
  test(`no mention inside a word, after a space or past the cap: ${JSON.stringify(text)}`, () => {
    assert.equal(at(text), null);
  });
}

test("the query stops at the caret, the word goes on after it", () => {
  assert.deepEqual(at("see @REQ-12 now", 8), { start: 4, end: 11, query: "REQ" });
});

test("picking writes the key and one space, with the caret after it", () => {
  const mention = mentionAt("compare @req", 12);
  assert.ok(mention);
  assert.deepEqual(insertKey("compare @req", mention, "REQ-12"), { text: "compare REQ-12 ", caret: 15 });
});

test("picking inside a sentence replaces the whole word and keeps the space after", () => {
  const text = "is @REQ-1x linked?";
  const mention = mentionAt(text, 7);
  assert.ok(mention);
  assert.deepEqual(insertKey(text, mention, "REQ-12"), { text: "is REQ-12 linked?", caret: 10 });
});
