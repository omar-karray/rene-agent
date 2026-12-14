// The panel and the card share which story is being edited (board 7): the card's ask is taken once, the editing set
// tells its listeners on each change only. `node --test`, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  askedNow,
  editingNow,
  requestEdit,
  setEditing,
  subscribeEditing,
  takeEditRequest,
} from "./story-editing.ts";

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
  const stop = subscribeEditing(() => (told += 1));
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

test("the editing set changes by snapshot and tells its listeners once per change", () => {
  let told = 0;
  const stop = subscribeEditing(() => (told += 1));
  const before = editingNow();
  setEditing(32, true);
  setEditing(32, true); // no change, no word
  assert.equal(told, 1);
  assert.ok(editingNow().has(32));
  assert.notEqual(editingNow(), before);
  setEditing(32, false);
  assert.equal(told, 2);
  assert.equal(editingNow().has(32), false);
  stop();
  setEditing(7, true);
  assert.equal(told, 2);
  setEditing(7, false);
});
