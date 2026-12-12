/**
 * The kit board rendered on the server (board.tsx, column.tsx, item.tsx), and a keyboard drag driven through the
 * pieces the board wires into the drag library (dnd.ts: the keyboard's coordinates, the collision detection, the
 * place a drag is over; model.ts: the outcome and the announcements) on measured rectangles, as the browser measures
 * them. The DOM events themselves (keydown on the focused card, the live region's text) are the library's, checked in
 * the browser by the lane's shots. Placeholder items and English words: the kit names no product.
 */
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import type { ClientRect, CollisionDetection, KeyboardCoordinateGetter } from "@dnd-kit/core";
import { renderToStaticMarkup } from "react-dom/server";
import { Board } from "./board";
import { BoardColumn, COLUMN_LOOK, ColumnHead } from "./column";
import { BOARD_KEYS, boardCollision, boardKeyboard, columnDropId, placeOf } from "./dnd";
import { BoardHandle, BoardItem, cardOpener, GhostSlot, ITEM_MOVED } from "./item";
import { announcer, dropOutcome, homeOf, itemsIn, NO_REORDER, type BoardModel, type BoardWords, type Place } from "./model";

type Reason = "no-bugs";

const BOARD: BoardModel<Reason> = {
  columns: [
    { id: "todo" },
    { id: "doing", reorder: false },
    { id: "done", accepts: (item) => (item.group === "bug" ? "no-bugs" : true) },
    { id: "later" },
  ],
  items: [
    { id: "a", column: "todo" },
    { id: "b", column: "todo", group: "bug" },
    { id: "c", column: "todo" },
    { id: "d", column: "doing" },
    { id: "e", column: "later" },
  ],
};

const NAMES: Record<string, string> = { todo: "To do", doing: "Doing", done: "Done", later: "Later" };

const WORDS: BoardWords<Reason> = {
  roleDescription: "draggable card",
  instructions: "Space picks a card up.",
  itemName: (item) => `Item ${item.id.toUpperCase()}`,
  columnName: (column) => NAMES[column.id],
  refusal: (reason, _item, column) => (reason === NO_REORDER ? `${NAMES[column.id]} keeps its order.` : "Done takes no bugs."),
  pickedUp: (at) => `Picked up ${at.item}, ${at.position} of ${at.total} in ${at.column}.`,
  overPosition: (at) => `${at.item}: ${at.position} of ${at.total} in ${at.column}.`,
  overColumn: (item, column) => `${item} over ${column}.`,
  overRefused: (item, column, refusal) => `${item} over ${column}: ${refusal}`,
  moved: (item, from, to) => `${item} dropped on ${to}, from ${from}.`,
  reordered: (at) => `${at.item} dropped at ${at.position} of ${at.total}.`,
  refused: (item, refusal) => `${item} went back: ${refusal}`,
  cancelled: (at) => `${at.item} went back to ${at.position} of ${at.total} in ${at.column}.`,
};

const noop = () => {};

function sample(options: { handle?: boolean; folded?: boolean } = {}) {
  const card = (id: string) => (
    <BoardItem key={id} id={id} drag={options.handle ? "handle" : "card"} moved={id === "c"}>
      <article>
        CARD-{id}
        {options.handle ? <BoardHandle /> : null}
      </article>
    </BoardItem>
  );
  return renderToStaticMarkup(
    <Board columns={BOARD.columns} items={BOARD.items} words={WORDS} overlay={(i) => <article>CARD-{i.id}</article>} onDrop={noop}>
      {BOARD.columns.map((column) => (
        <BoardColumn
          key={column.id}
          id={column.id}
          folded={column.id === "later" && options.folded}
          head={<ColumnHead title={`HEAD-${column.id}`} count={itemsIn(BOARD, column.id).length} />}
          note={column.id === "doing" ? "NOTE-doing" : undefined}
          dropNote={`DROP-${column.id}`}
        >
          {itemsIn(BOARD, column.id).map(card)}
          {column.id === "todo" ? <GhostSlot>GHOST-x</GhostSlot> : null}
        </BoardColumn>
      ))}
    </Board>,
  );
}

/** Every opening tag carrying `marker`. */
const tags = (html: string, marker: string) => [...html.matchAll(new RegExp(`<[^>]*${marker}[^>]*>`, "g"))].map((m) => m[0]);

test("each card is a button for assistive tech: the app's name and role description, focusable, the instructions", () => {
  const html = sample();
  const cards = tags(html, 'aria-roledescription="draggable card"');
  assert.equal(cards.length, 5, "every card");
  for (const [i, id] of ["a", "b", "c", "d", "e"].entries()) {
    assert.match(cards[i], /role="button"/);
    assert.match(cards[i], /tabindex="0"/);
    assert.match(cards[i], new RegExp(`aria-label="Item ${id.toUpperCase()}"`));
    assert.match(cards[i], /aria-describedby="[^"]+"/, "the instructions' hidden text, drawn in the browser");
    assert.match(cards[i], /focus-visible:ring-3 focus-visible:ring-ring\/50/);
  }
  assert.match(cards[2], /data-moved="true"/);
  assert.ok(ITEM_MOVED.split(" ").every((c) => cards[2].includes(c)), "the moved look on the moved card only");
  assert.doesNotMatch(cards[0], /data-moved|outline-dashed/);
});

test("columns: a labelled drop area at rest, its head, its note at rest, the drop note only under a card", () => {
  const html = sample();
  const columns = tags(html, 'data-slot="board-column"');
  assert.equal(columns.length, 4);
  assert.match(columns[0], /aria-label="To do"/);
  assert.ok(columns.every((c) => /data-state="rest"/.test(c) && c.includes(COLUMN_LOOK.rest)));
  assert.match(html, /HEAD-doing<\/h3>/);
  assert.match(html, /NOTE-doing/);
  assert.doesNotMatch(html, /DROP-/, "no drop note at rest");
  assert.match(html, /<li data-slot="ghost-slot"[^>]*border-dashed border-info-line[^>]*>GHOST-x<\/li>/);
});

test("folded: the column keeps its head and takes a drop, its cards are not drawn", () => {
  const html = sample({ folded: true });
  const later = tags(html, 'aria-label="Later"')[0];
  assert.match(later, /data-folded="true"/);
  assert.match(later, /w-33/);
  assert.match(html, /HEAD-later/);
  assert.doesNotMatch(html, /CARD-e/);
  assert.match(sample(), /CARD-e/);
});

test("drag by the handle: the card is no button, its handle is, with the same words", () => {
  const html = sample({ handle: true });
  const handles = tags(html, 'data-slot="board-handle"');
  assert.equal(handles.length, 5);
  assert.match(handles[0], /role="button"[^>]*aria-roledescription="draggable card"|aria-roledescription="draggable card"[^>]*role="button"/);
  assert.match(handles[0], /aria-label="Item A"/);
  assert.equal(tags(html, 'role="button"').length, 5, "only the handles are buttons");
});

test("no word of its own: every text the board draws is the app's", () => {
  const html = sample();
  const texts = [...html.matchAll(/>([^<>]+)</g)].map((m) => m[1].trim()).filter(Boolean);
  const given = new Set(["HEAD-todo", "HEAD-doing", "HEAD-done", "HEAD-later", "NOTE-doing", "GHOST-x", "3", "1", "0", "CARD-a", "CARD-b", "CARD-c", "CARD-d", "CARD-e"]);
  assert.deepEqual(texts.filter((t) => !given.has(t)), []);
  const labels = [...html.matchAll(/aria-(?:label|roledescription)="([^"]+)"/g)].map((m) => m[1]);
  assert.ok(labels.every((l) => /^Item [A-E]$|^draggable card$|^(To do|Doing|Done|Later)$/.test(l)), labels.join(", "));
});

test("the looks are the theme's tokens: no colour of its own", () => {
  const dir = import.meta.dirname;
  for (const name of readdirSync(dir).filter((n) => /\.tsx?$/.test(n) && !n.includes(".test."))) {
    const text = readFileSync(join(dir, name), "utf8");
    assert.doesNotMatch(text, /#[0-9a-fA-F]{3,8}\b|rgb\(|oklch\(/, `${name}: an inline colour`);
    assert.doesNotMatch(text, /René|Rene\b|Cadenza|@\/components\/locale|lib\/i18n/, `${name}: a product's word`);
  }
  assert.match(COLUMN_LOOK.accepting, /border-dashed border-info-line bg-info-subtle/);
  assert.match(COLUMN_LOOK.refusing, /border-dashed/);
  assert.doesNotMatch(COLUMN_LOOK.refusing, /info/);
});

// ------------------------------------------------------------------ a keyboard drag on measured rectangles

/** The board as the browser lays it out: four 288 px columns 12 px apart, cards 72 px high, 8 px apart, under a 64 px head. */
const COLUMN_W = 288;
const rect = (left: number, top: number, width: number, height: number): ClientRect => ({
  left,
  top,
  width,
  height,
  right: left + width,
  bottom: top + height,
});
const RECTS = new Map<string, ClientRect>();
BOARD.columns.forEach((column, c) => {
  const left = c * (COLUMN_W + 12);
  RECTS.set(columnDropId(column.id), rect(left, 0, COLUMN_W, 480));
  itemsIn(BOARD, column.id).forEach((id, i) => RECTS.set(id, rect(left + 8, 64 + i * 80, COLUMN_W - 16, 72)));
});
const CONTAINERS = [...RECTS.keys()].map((id) => ({ id, key: id, disabled: false, data: { current: {} }, node: { current: null }, rect: { current: null } }));

/** One keyboard drag: the dragged card's rectangle, what it is over, the lines a screen reader hears. */
function keyboardDrag(itemId: string) {
  const keys = boardKeyboard(BOARD) as KeyboardCoordinateGetter;
  const detect = boardCollision(BOARD) as CollisionDetection;
  const say = announcer(BOARD, WORDS);
  const start = RECTS.get(itemId) as ClientRect;
  let dragged = start;
  let place: Place | null = homeOf(BOARD, itemId);
  let heard: Place | null = place;
  const lines = [say.pickedUp(itemId)];
  const over = () => {
    const hits = detect({
      active: { id: itemId } as never,
      collisionRect: dragged,
      droppableRects: RECTS as never,
      droppableContainers: CONTAINERS as never,
      pointerCoordinates: null,
    });
    return placeOf(BOARD, hits[0]?.id);
  };
  return {
    press(code: string) {
      let prevented = false;
      const event = { code, preventDefault: () => (prevented = true) } as unknown as KeyboardEvent;
      const to = keys(event, {
        active: itemId,
        currentCoordinates: { x: dragged.left, y: dragged.top },
        context: { over: place ? { id: place.index === null ? columnDropId(place.column) : itemsIn(BOARD, place.column)[place.index] } : null, droppableRects: RECTS, collisionRect: dragged } as never,
      });
      if (to) dragged = rect(to.x, to.y, start.width, start.height);
      place = over();
      const line = say.over(itemId, place, heard);
      if (place) heard = place;
      if (line) lines.push(line);
      return { moved: Boolean(to), prevented };
    },
    drop() {
      const outcome = dropOutcome(BOARD, itemId, place);
      lines.push(say.dropped(outcome));
      return outcome;
    },
    cancel() {
      const outcome = dropOutcome(BOARD, itemId, null);
      lines.push(say.dropped(outcome));
      return outcome;
    },
    lines,
  };
}

test("the keyboard's keys: Space picks up; Space or Enter drops (Enter never picks up: the app's card keeps it); Escape", () => {
  assert.deepEqual(BOARD_KEYS, { start: ["Space"], end: ["Space", "Enter"], cancel: ["Escape"] });
});

test("keyboard pick-up, → → ← and drop: over Doing, over Done that refuses the bug, back over Doing, dropped: moved", () => {
  const drag = keyboardDrag("b");
  assert.deepEqual(drag.press("ArrowRight"), { moved: true, prevented: true });
  drag.press("ArrowRight");
  drag.press("ArrowRight");
  drag.press("ArrowLeft");
  drag.press("ArrowLeft");
  assert.deepEqual(drag.drop(), { kind: "moved", itemId: "b", from: "todo", to: "doing" });
  assert.deepEqual(drag.lines, [
    "Picked up Item B, 2 of 3 in To do.",
    "Item B over Doing.",
    "Item B over Done: Done takes no bugs.",
    "Item B over Later.",
    "Item B over Done: Done takes no bugs.",
    "Item B over Doing.",
    "Item B dropped on Doing, from To do.",
  ]);
});

test("keyboard drop on a column that refuses: refused, the card goes back with the app's words", () => {
  const drag = keyboardDrag("b");
  drag.press("ArrowRight");
  drag.press("ArrowRight");
  assert.deepEqual(drag.drop(), { kind: "refused", itemId: "b", from: "todo", to: "done", reason: "no-bugs" });
  assert.equal(drag.lines.at(-1), "Item B went back: Done takes no bugs.");
});

test("keyboard ↓ in a column that reorders: a new index, then dropped: reordered; Escape: cancelled", () => {
  const drag = keyboardDrag("a");
  drag.press("ArrowDown");
  drag.press("ArrowDown");
  assert.equal(drag.press("ArrowDown").moved, false, "the bottom: no move");
  assert.deepEqual(drag.drop(), { kind: "reordered", itemId: "a", column: "todo", from: 0, to: 2 });
  assert.deepEqual(drag.lines, ["Picked up Item A, 1 of 3 in To do.", "Item A: 2 of 3 in To do.", "Item A: 3 of 3 in To do.", "Item A dropped at 3 of 3."]);
  const back = keyboardDrag("a");
  back.press("ArrowRight");
  assert.deepEqual(back.cancel(), { kind: "cancelled", itemId: "a", from: "todo" });
  assert.equal(back.lines.at(-1), "Item A went back to 1 of 3 in To do.");
});

test("keyboard in a column that keeps its order: ↑ ↓ do nothing, a drop there is refused (no reorder), back home is said", () => {
  const drag = keyboardDrag("d");
  assert.equal(drag.press("ArrowDown").moved, false);
  drag.press("ArrowLeft");
  drag.press("ArrowRight");
  assert.deepEqual(drag.drop(), { kind: "refused", itemId: "d", from: "doing", to: "doing", reason: NO_REORDER });
  assert.deepEqual(drag.lines, [
    "Picked up Item D, 1 of 1 in Doing.",
    "Item D over To do.",
    "Item D: 1 of 1 in Doing.",
    "Item D went back: Doing keeps its order.",
  ]);
});

test("a pointer in a column's head counts as over the column; outside every column, over nothing", () => {
  const detect = boardCollision(BOARD) as CollisionDetection;
  const hit = (x: number, y: number) =>
    detect({
      active: { id: "a" } as never,
      collisionRect: rect(x - 100, y - 30, 272, 72),
      droppableRects: RECTS as never,
      droppableContainers: CONTAINERS as never,
      pointerCoordinates: { x, y },
    })[0]?.id;
  assert.equal(hit(2 * 300 + 100, 20), columnDropId("done"), "another column: the column, never its cards");
  assert.equal(hit(2 * 300 + 100, 100), columnDropId("done"));
  assert.equal(hit(100, 64 + 2 * 80 + 30), "c", "its own column reorders: the nearest card's slot");
  assert.equal(hit(5000, 5000), undefined, "nowhere");
});

test("a card that opens: a click while nothing drags, Enter while it is not dragged; the library's key handler first", () => {
  let opened = 0;
  const heard: string[] = [];
  const open = () => (opened += 1);
  const library = (event: { key: string }) => heard.push(event.key);
  const key = (k: string, defaultPrevented = false) =>
    ({ key: k, defaultPrevented, target: null, currentTarget: null }) as unknown as Parameters<ReturnType<typeof cardOpener>["onKeyDown"]>[0];
  const click = { target: null, currentTarget: null };

  const rest = cardOpener(open, { dragging: false, isDragging: false }, library);
  rest.onClick(click);
  rest.onKeyDown(key("Enter"));
  rest.onKeyDown(key("Space"));
  assert.equal(opened, 2, "a click and Enter open; Space does not");
  assert.deepEqual(heard, ["Enter", "Space"], "the library hears every key first");

  const lifted = cardOpener(open, { dragging: true, isDragging: true }, library);
  lifted.onClick(click);
  lifted.onKeyDown(key("Enter"));
  assert.equal(opened, 2, "while a card is dragged, Enter drops it and a click opens nothing");

  cardOpener(open, { dragging: false, isDragging: false }).onKeyDown(key("Enter", true));
  assert.equal(opened, 2, "a key the library took is not the card's");
});
