/**
 * The kit board's model (model.ts): every drop outcome, a column's predicate, a column that keeps its order, the
 * columns' looks while a card is dragged, keyboard moves, and the screen-reader lines built from the words given.
 * Placeholder items and English words: the kit names no product.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  announcer,
  canDrop,
  columnState,
  dropOutcome,
  homeOf,
  itemsIn,
  keyboardStep,
  NO_REORDER,
  samePlace,
  type BoardModel,
  type BoardWords,
} from "./model";

type Reason = "no-bugs";

/** Three columns: « todo » reorders, « doing » keeps its order, « done » takes no bug. */
const BOARD: BoardModel<Reason> = {
  columns: [
    { id: "todo" },
    { id: "doing", reorder: false },
    { id: "done", accepts: (item) => (item.group === "bug" ? "no-bugs" : true) },
  ],
  items: [
    { id: "a", column: "todo" },
    { id: "b", column: "todo", group: "bug" },
    { id: "c", column: "todo" },
    { id: "d", column: "doing" },
    { id: "e", column: "doing" },
    { id: "f", column: "done" },
  ],
};

const NAMES: Record<string, string> = { todo: "To do", doing: "Doing", done: "Done" };

/** Words that show what they were given, so a test reads which pieces made the line. */
const WORDS: BoardWords<Reason> = {
  roleDescription: "draggable card",
  instructions: "Space picks a card up.",
  itemName: (item) => `Item ${item.id.toUpperCase()}`,
  columnName: (column) => NAMES[column.id],
  refusal: (reason, item, column) => (reason === NO_REORDER ? `${column.id} keeps its order` : `${column.id} takes no bugs (${item.id})`),
  pickedUp: (at) => `picked ${at.item} in ${at.column}, ${at.position}/${at.total}`,
  overPosition: (at) => `over ${at.position}/${at.total} in ${at.column}`,
  overColumn: (item, column) => `${item} over ${column}`,
  overRefused: (item, column, refusal) => `${item} over ${column}: ${refusal}`,
  moved: (item, from, to) => `${item} from ${from} to ${to}`,
  reordered: (at) => `${at.item} now ${at.position}/${at.total}`,
  refused: (item, refusal) => `${item} back: ${refusal}`,
  cancelled: (at) => `${at.item} back at ${at.position}/${at.total} in ${at.column}`,
};

test("the board's shape: a column's cards in the app's order, an item's place", () => {
  assert.deepEqual(itemsIn(BOARD, "todo"), ["a", "b", "c"]);
  assert.deepEqual(itemsIn(BOARD, "done"), ["f"]);
  assert.deepEqual(homeOf(BOARD, "c"), { column: "todo", index: 2 });
  assert.throws(() => homeOf(BOARD, "zz"), /no item zz/);
});

test("canDrop: the app's predicate decides; its own column, or a column with no predicate, takes it", () => {
  const [todo, , done] = BOARD.columns;
  const bug = { id: "b", column: "todo", group: "bug" };
  assert.deepEqual(canDrop(bug, done), { ok: false, reason: "no-bugs" });
  assert.deepEqual(canDrop({ id: "a", column: "todo" }, done), { ok: true });
  assert.deepEqual(canDrop(bug, todo), { ok: true });
  assert.deepEqual(canDrop({ id: "x", column: "done", group: "bug" }, done), { ok: true }, "its own column takes it");
});

test("a drop on another column that takes it: moved, an intent (nothing moves in the model)", () => {
  assert.deepEqual(dropOutcome(BOARD, "a", { column: "doing", index: null }), { kind: "moved", itemId: "a", from: "todo", to: "doing" });
  assert.deepEqual(dropOutcome(BOARD, "d", { column: "done", index: 0 }), { kind: "moved", itemId: "d", from: "doing", to: "done" });
  assert.deepEqual(itemsIn(BOARD, "todo"), ["a", "b", "c"], "the board is the app's: the model never moves an item");
});

test("a drop on a column that refuses it: refused with the app's reason key", () => {
  assert.deepEqual(dropOutcome(BOARD, "b", { column: "done", index: null }), {
    kind: "refused",
    itemId: "b",
    from: "todo",
    to: "done",
    reason: "no-bugs",
  });
});

test("within a column that reorders: reordered to the new index; back at its own index: cancelled", () => {
  assert.deepEqual(dropOutcome(BOARD, "a", { column: "todo", index: 2 }), { kind: "reordered", itemId: "a", column: "todo", from: 0, to: 2 });
  assert.deepEqual(dropOutcome(BOARD, "c", { column: "todo", index: 0 }), { kind: "reordered", itemId: "c", column: "todo", from: 2, to: 0 });
  assert.deepEqual(dropOutcome(BOARD, "b", { column: "todo", index: 1 }), { kind: "cancelled", itemId: "b", from: "todo" });
  assert.deepEqual(dropOutcome(BOARD, "b", { column: "todo", index: null }), { kind: "cancelled", itemId: "b", from: "todo" });
});

test("reorder off: any drop in its own column is refused with the kit's NO_REORDER, the card goes back", () => {
  for (const index of [0, 1, null]) {
    assert.deepEqual(dropOutcome(BOARD, "d", { column: "doing", index }), {
      kind: "refused",
      itemId: "d",
      from: "doing",
      to: "doing",
      reason: NO_REORDER,
    });
  }
});

test("outside every column, or on a column the board does not have: cancelled", () => {
  assert.deepEqual(dropOutcome(BOARD, "a", null), { kind: "cancelled", itemId: "a", from: "todo" });
  assert.deepEqual(dropOutcome(BOARD, "a", { column: "nowhere", index: null }), { kind: "cancelled", itemId: "a", from: "todo" });
  assert.throws(() => dropOutcome(BOARD, "zz", null), /no item zz/);
});

test("the columns' looks: rest when nothing is dragged, home for its own, accepting or refusing only under the card", () => {
  assert.equal(columnState(BOARD, "done", null, null), "rest");
  assert.equal(columnState(BOARD, "todo", "a", { column: "done", index: null }), "home");
  assert.equal(columnState(BOARD, "done", "a", { column: "done", index: null }), "accepting");
  assert.equal(columnState(BOARD, "done", "b", { column: "done", index: null }), "refusing");
  assert.equal(columnState(BOARD, "doing", "b", { column: "done", index: null }), "rest", "not under the card");
});

test("samePlace: its own column over no index, its own index, or anywhere when it keeps its order, is home", () => {
  assert.ok(samePlace(BOARD, "b", { column: "todo", index: null }, { column: "todo", index: 1 }));
  assert.ok(!samePlace(BOARD, "b", { column: "todo", index: 0 }, { column: "todo", index: 1 }));
  assert.ok(samePlace(BOARD, "d", { column: "doing", index: 1 }, { column: "doing", index: null }));
  assert.ok(samePlace(BOARD, "a", { column: "done", index: null }, { column: "done", index: null }));
  assert.ok(!samePlace(BOARD, "a", { column: "done", index: null }, null));
});

test("keyboard: ← → go column to column (back home on its own place), ↑ ↓ only where its column reorders", () => {
  const home = homeOf(BOARD, "b");
  assert.deepEqual(keyboardStep(BOARD, "b", home, "ArrowRight"), { column: "doing", index: null });
  assert.deepEqual(keyboardStep(BOARD, "b", { column: "doing", index: null }, "ArrowRight"), { column: "done", index: null }, "a refusing column too");
  assert.equal(keyboardStep(BOARD, "b", { column: "done", index: null }, "ArrowRight"), null, "the right edge");
  assert.equal(keyboardStep(BOARD, "b", home, "ArrowLeft"), null, "the left edge");
  assert.deepEqual(keyboardStep(BOARD, "b", { column: "doing", index: null }, "ArrowLeft"), home, "back on its own place");
  assert.deepEqual(keyboardStep(BOARD, "b", home, "ArrowDown"), { column: "todo", index: 2 });
  assert.deepEqual(keyboardStep(BOARD, "b", home, "ArrowUp"), { column: "todo", index: 0 });
  assert.equal(keyboardStep(BOARD, "a", homeOf(BOARD, "a"), "ArrowUp"), null, "the top");
  assert.equal(keyboardStep(BOARD, "c", { column: "todo", index: 2 }, "ArrowDown"), null, "the bottom");
  assert.equal(keyboardStep(BOARD, "d", homeOf(BOARD, "d"), "ArrowDown"), null, "a column that keeps its order");
  assert.equal(keyboardStep(BOARD, "b", { column: "done", index: null }, "ArrowDown"), null, "another column has no place in it");
});

test("the announcements are the app's words: picked up, over, dropped, cancelled", () => {
  const say = announcer(BOARD, WORDS);
  assert.equal(say.pickedUp("b"), "picked Item B in To do, 2/3");
  const home = homeOf(BOARD, "b");
  assert.equal(say.over("b", home, home), undefined, "the pick-up's own place says nothing new");
  assert.equal(say.over("b", null, home), undefined, "over no column");
  assert.equal(say.over("b", { column: "todo", index: 2 }, home), "over 3/3 in To do");
  assert.equal(say.over("b", { column: "doing", index: null }, home), "Item B over Doing");
  assert.equal(say.over("b", { column: "done", index: null }, home), "Item B over Done: done takes no bugs (b)");
  assert.equal(say.over("b", home, { column: "doing", index: null }), "over 2/3 in To do", "back home says where");
  assert.equal(say.over("d", { column: "doing", index: null }, { column: "done", index: null }), "over 1/2 in Doing");
  assert.equal(say.dropped({ kind: "moved", itemId: "a", from: "todo", to: "doing" }), "Item A from To do to Doing");
  assert.equal(say.dropped({ kind: "reordered", itemId: "a", column: "todo", from: 0, to: 2 }), "Item A now 3/3");
  assert.equal(say.dropped({ kind: "refused", itemId: "b", from: "todo", to: "done", reason: "no-bugs" }), "Item B back: done takes no bugs (b)");
  assert.equal(say.dropped({ kind: "refused", itemId: "d", from: "doing", to: "doing", reason: NO_REORDER }), "Item D back: doing keeps its order");
  assert.equal(say.dropped({ kind: "cancelled", itemId: "e", from: "doing" }), "Item E back at 2/2 in Doing");
});
