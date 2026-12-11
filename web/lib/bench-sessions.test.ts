// The workbench's sessions (lib/bench-sessions.ts): the name previewed as the API makes it, a session's figures added
// up, the run options' default. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { canOpenIn, DEFAULT_RUN, namePreview, oneChatEach, optionsChanged, sessionFigures, slugOf } from "./bench-sessions.ts";
import type { SessionRow } from "../components/bench/api.ts";

test("the model's slug is its last path segment, in the bench's form", () => {
  assert.equal(slugOf("google/gemma-4-26b-a4b"), "gemma-4-26b-a4b");
  assert.equal(slugOf("Mistral Medium_2.5"), "mistral-medium-2.5");
  assert.equal(slugOf("vendor/--"), "model");
  assert.equal(slugOf("x".repeat(80)).length, 50);
});

test("the name previewed: the PO's, normalised; else the slug and four digits the API draws", () => {
  assert.deepEqual(namePreview("google/gemma-4-26b-a4b", ""), { name: "gemma-4-26b-a4b-····", generated: true, tooLong: false });
  assert.deepEqual(namePreview("google/gemma-4-26b-a4b", "  Gemma4 testing ToolV1 "), {
    name: "gemma4-testing-toolv1",
    generated: false,
    tooLong: false,
  });
  assert.equal(namePreview(null, "!!").name, "model-····"); // nothing usable typed: the API names it
  assert.equal(namePreview("m", "a".repeat(61)).tooLong, true);
});

test("a session's figures: answered of the set, not answered added up, code's verdicts, the PO's grades", () => {
  const row = {
    questions: 20,
    totals: { passed: 9, partial: 2, failed: 1, not_answered: { provider: 2, timeout: 1 } },
    grades: { answered: 12, graded: 8, mean: 3.9, counts: {}, good_share: 0.75 },
  } as unknown as SessionRow;
  assert.deepEqual(sessionFigures(row), {
    questions: 20,
    answered: 12,
    notAnswered: 3,
    passed: 9,
    partial: 2,
    failed: 1,
    graded: 8,
    mean: 3.9,
  });
});

test("the run options start plain, and any change shows", () => {
  assert.equal(optionsChanged(DEFAULT_RUN), false);
  assert.equal(optionsChanged({ ...DEFAULT_RUN, repeat: 3 }), true);
  assert.equal(optionsChanged({ ...DEFAULT_RUN, newSession: true }), true);
});

test("one session, one chat: the same session in A and B stays in A, B is cleared", () => {
  assert.deepEqual(oneChatEach({ a: 12, b: 12 }), { a: 12, b: null });
  assert.deepEqual(oneChatEach({ a: 12, b: 15 }), { a: 12, b: 15 });
  assert.deepEqual(oneChatEach({ a: null, b: 15 }), { a: null, b: 15 });
  assert.deepEqual(oneChatEach({ a: null, b: null }), { a: null, b: null });
});

test("a session opens in a chat only when the other chat does not show it", () => {
  const ids = { a: 12, b: 15 };
  assert.equal(canOpenIn("b", 12, ids), false); // already open in A
  assert.equal(canOpenIn("a", 15, ids), false); // already open in B
  assert.equal(canOpenIn("a", 12, ids), true); // where it is: nothing changes
  assert.equal(canOpenIn("b", 20, ids), true);
  assert.equal(canOpenIn("b", 12, { a: null, b: null }), true);
});
