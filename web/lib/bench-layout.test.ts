// The question workbench's layout as the browser keeps it (lib/bench-layout.ts, TC.17; round 9: chats as columns): a
// stored layout reads back field by field; the open chats share the width as columns, the ones that cannot fit as rails.
// `node --test` strips the types.
import assert from "node:assert/strict";
import { test } from "node:test";
import { chatColumns, CHAT_MIN_PX, CHAT_RAIL_PX, DEFAULT_LAYOUT, panesShown, parseLayout, roomOf, toggleFold, unfoldQuestions } from "./bench-layout.ts";

const DEFAULT = { split: 0.55, questionsFolded: false, panel: 0.32 };

test("a stored layout reads back as written", () => {
  const layout = { split: 0.4, questionsFolded: true, panel: 0.4 };
  assert.deepEqual(parseLayout(JSON.stringify(layout)), layout);
  assert.deepEqual(parseLayout(null), DEFAULT);
  assert.deepEqual(DEFAULT_LAYOUT, DEFAULT);
});

for (const stored of ["", "{", "[]", "null", "42", '"layout"']) {
  test(`anything that is not a layout is the default: ${JSON.stringify(stored)}`, () => {
    assert.deepEqual(parseLayout(stored), DEFAULT);
  });
}

test("each field falls back on its own; v3's chat fields are dropped", () => {
  const stored = { split: 2, stack: "half", questionsFolded: "yes", chatFolded: "c", both: "yes", panel: 0.9 };
  assert.deepEqual(parseLayout(JSON.stringify(stored)), {
    split: 0.75, // clamped to the max
    questionsFolded: false,
    panel: 0.5, // clamped to the max
  });
  assert.equal(parseLayout(JSON.stringify({ split: -1 })).split, 0.25);
});

test("the questions fold and unfold", () => {
  assert.equal(toggleFold(DEFAULT_LAYOUT, "questions").questionsFolded, true);
  assert.deepEqual(toggleFold(toggleFold(DEFAULT_LAYOUT, "questions"), "questions"), DEFAULT_LAYOUT);
});

// Round 9 (owner, 2026-12-11: « Chat A, Chat B, also Chat C and a 4th »): the open chats side by side, in their letters'
// order; the width that cannot hold them all gives the focused one (and its neighbours) the room, the others rails.
const room = (wide: number, rails: number, add: boolean) => wide * CHAT_MIN_PX + rails * CHAT_RAIL_PX + (add ? CHAT_RAIL_PX : 0);

test("chats: every open chat a column when the width holds them all", () => {
  assert.deepEqual(chatColumns(["a"], "a", 1200, true), { wide: ["a"], rails: [] });
  assert.deepEqual(chatColumns(["a", "b"], "a", room(2, 0, true), true), { wide: ["a", "b"], rails: [] });
  assert.deepEqual(chatColumns(["a", "b", "c", "d"], "c", room(4, 0, false), false), { wide: ["a", "b", "c", "d"], rails: [] });
  assert.deepEqual(chatColumns([], null, 1200, true), { wide: [], rails: [] });
});

test("chats: short of width, the focused chat stays a column, its neighbours as the room allows, the rest rails", () => {
  // Room for one: the focused chat, the others rails, in their places.
  assert.deepEqual(chatColumns(["a", "b"], "b", room(1, 1, true), true), { wide: ["b"], rails: ["a"] });
  assert.deepEqual(chatColumns(["a", "b", "c", "d"], "a", room(1, 3, false), false), { wide: ["a"], rails: ["b", "c", "d"] });
  // Room for two of four: the focused one and the next (the window stays inside the row).
  assert.deepEqual(chatColumns(["a", "b", "c", "d"], "b", room(2, 2, false), false), { wide: ["b", "c"], rails: ["a", "d"] });
  assert.deepEqual(chatColumns(["a", "b", "c", "d"], "d", room(2, 2, false), false), { wide: ["c", "d"], rails: ["a", "b"] });
  // Always one column, however narrow; a focus that is not open counts as the first.
  assert.deepEqual(chatColumns(["a", "c"], "b", 100, true), { wide: ["a"], rails: ["c"] });
});

test("chats: closing one keeps the others' letters and places; the « + Chat » rail takes its room only while a chat is free", () => {
  assert.deepEqual(chatColumns(["a", "c", "d"], "c", room(3, 0, true), true), { wide: ["a", "c", "d"], rails: [] });
  assert.deepEqual(chatColumns(["a", "c", "d"], "c", room(3, 0, true) - 1, true), { wide: ["c", "d"], rails: ["a"] });
});

test("the room: three panes from 1280 px, two from 1024 px, else stacked", () => {
  assert.equal(roomOf(true, true), "three");
  assert.equal(roomOf(true, false), "two");
  assert.equal(roomOf(false, false), "stacked");
});

test("three panes' room: the stored fold as it is, the question's panel docked beside the chats", () => {
  assert.deepEqual(panesShown("three", false, true), { questionsFolded: false, questionsMadeRoom: false, panel: "docked" });
  assert.deepEqual(panesShown("three", true, true), { questionsFolded: true, questionsMadeRoom: false, panel: "docked" });
});

test("two panes' room (1024): the panel still docks, the questions give way to their rail while it is open", () => {
  assert.deepEqual(panesShown("two", false, true), { questionsFolded: true, questionsMadeRoom: true, panel: "docked" });
  assert.deepEqual(panesShown("two", false, false), { questionsFolded: false, questionsMadeRoom: false, panel: "docked" });
  assert.deepEqual(panesShown("two", true, true), { questionsFolded: true, questionsMadeRoom: false, panel: "docked" }, "folded by hand: the PO's");
  // Unfolding the rail there closes the panel (the selection stays); with three panes' room the panel stays.
  assert.deepEqual(unfoldQuestions("two", true), { closePanel: true });
  assert.deepEqual(unfoldQuestions("two", false), { closePanel: false });
  assert.deepEqual(unfoldQuestions("three", true), { closePanel: false });
});

test("stacked (a phone): the panes stack, never folded, the panel a sheet over the page", () => {
  assert.deepEqual(panesShown("stacked", true, true), { questionsFolded: false, questionsMadeRoom: false, panel: "sheet" });
});
