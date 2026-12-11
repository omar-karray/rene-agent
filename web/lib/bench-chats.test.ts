// The workbench's chats (lib/bench-chats.ts, round 9: up to four, A to D): opening one takes the first free letter, a
// fifth is refused, closing one keeps the others' letters (and so their colours), one session shows in one chat only.
// `node --test` strips the types.
import assert from "node:assert/strict";
import { test } from "node:test";
import { closeChat, focusAfterClose, freeSlot, NO_CHATS, openChat, openSlots, SLOT_COLOR } from "./bench-chats.ts";

const ids = (a: number | null, b: number | null = null, c: number | null = null, d: number | null = null) => ({ a, b, c, d });

test("adding a chat takes the first free letter; the chats open read in letter order", () => {
  const one = openChat(NO_CHATS, 12);
  assert.deepEqual(one, { ids: ids(12), slot: "a" });
  const two = openChat(ids(12), 15);
  assert.deepEqual(two, { ids: ids(12, 15), slot: "b" });
  assert.deepEqual(openSlots(ids(12, null, 20)), ["a", "c"]);
  assert.equal(freeSlot(ids(12, null, 20)), "b");
});

test("a fifth chat is refused, nothing changes", () => {
  const full = ids(1, 2, 3, 4);
  assert.equal(freeSlot(full), null);
  assert.deepEqual(openChat(full, 9), { refused: "full", slot: null });
});

test("a session already open is not opened twice: the answer names its chat (the caller brings it to the front)", () => {
  assert.deepEqual(openChat(ids(12, 15), 15), { refused: "open", slot: "b" });
  // Into its own chat: nothing to do either.
  assert.deepEqual(openChat(ids(12, 15), 15, "b"), { refused: "open", slot: "b" });
});

test("another session into a chat replaces that chat's session, in place", () => {
  assert.deepEqual(openChat(ids(12, 15), 20, "a"), { ids: ids(20, 15), slot: "a" });
  // Into a free letter: that letter, even past a free one before it.
  assert.deepEqual(openChat(ids(12), 20, "c"), { ids: ids(12, null, 20), slot: "c" });
});

test("closing a chat frees its letter only: the others keep theirs, and their colours", () => {
  const before = ids(12, 15, 20, 22);
  const after = closeChat(before, "b");
  assert.deepEqual(after, ids(12, null, 20, 22));
  assert.deepEqual(openSlots(after), ["a", "c", "d"]);
  // Colours follow the letter, never the rank: C stays C's colour once B is gone.
  assert.equal(SLOT_COLOR.c, "var(--slot-c)");
  assert.deepEqual(Object.values(SLOT_COLOR), ["var(--slot-a)", "var(--slot-b)", "var(--slot-c)", "var(--slot-d)"]);
  // The next chat fills B again.
  assert.deepEqual(openChat(after, 30), { ids: ids(12, 30, 20, 22), slot: "b" });
});

test("closing the focused chat brings its next neighbour to the front, else the one before; none left: none", () => {
  assert.equal(focusAfterClose(["a", "b", "c"], "b", "b"), "c");
  assert.equal(focusAfterClose(["a", "b", "c"], "c", "c"), "b");
  assert.equal(focusAfterClose(["a", "b", "c"], "a", "c"), "a", "another chat closed: the focus stays");
  assert.equal(focusAfterClose(["a"], "a", "a"), null);
});
