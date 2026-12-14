// The card's « Modifier » asks the panel for the story's first pencil (board 7): the ask is taken once, and tells its
// listeners on each change only. `node --test`, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { askedNow, requestEdit, subscribeEditAsks, takeEditRequest } from "./story-editing.ts";

test("the card's « Modifier » is taken once by the panel that opens", () => {
  assert.equal(takeEditRequest(32), false);
  requestEdit(32);
  assert.ok(askedNow().has(32)); // a render reads it as often as it likes
  assert.equal(takeEditRequest(31), false);
  assert.equal(takeEditRequest(32), true);
  assert.equal(takeEditRequest(32), false); // used up: the next opening reads the story
});

test("a panel already open hears the ask: one word per ask and per take, a new snapshot each time", () => {
  let told = 0;
  const stop = subscribeEditAsks(() => (told += 1));
  const before = askedNow();
  requestEdit(9);
  requestEdit(9); // asked already: no word
  assert.equal(told, 1);
  assert.ok(askedNow().has(9) && askedNow() !== before);
  assert.equal(takeEditRequest(9), true);
  assert.equal(told, 2);
  assert.equal(askedNow().has(9), false);
  stop();
});
