/**
 * The kit board's bridge to the drag library (`@dnd-kit/core`, ADR-124): the drop areas' ids, where a drag is (a
 * `Place`) from what the library says it is over, the collision detection fit for columns and the keyboard's moves.
 * No React: the render test drives a keyboard drag through these with measured rectangles, as the browser does.
 */
import {
  closestCenter,
  pointerWithin,
  rectIntersection,
  type ClientRect,
  type Collision,
  type CollisionDetection,
  type KeyboardCoordinateGetter,
  type KeyboardCodes,
  type UniqueIdentifier,
} from "@dnd-kit/core";
import { columnOf, homeOf, itemOf, itemsIn, keyboardStep, reorders, type BoardModel, type MoveKey, type Place } from "./model";

/** A column's drop area: the whole column, its head included (an item's own id is its sortable slot). */
const COLUMN = "board-column:";
export const columnDropId = (column: string) => `${COLUMN}${column}`;

/**
 * The keys of a keyboard drag. Space picks up and drops; Enter drops but never picks up, so the app's card keeps Enter
 * to open it; Escape puts the card back.
 */
export const BOARD_KEYS: KeyboardCodes = { start: ["Space"], end: ["Space", "Enter"], cancel: ["Escape"] };

const MOVE_KEYS: readonly string[] = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"] satisfies MoveKey[];

/** Where a drag is, from the id the library says it is over (null: over nothing, or something not on this board). */
export function placeOf(board: BoardModel, overId: UniqueIdentifier | null | undefined): Place | null {
  if (overId === null || overId === undefined) return null;
  const id = String(overId);
  if (id.startsWith(COLUMN)) {
    const column = id.slice(COLUMN.length);
    return columnOf(board, column) ? { column, index: null } : null;
  }
  const item = itemOf(board, id);
  return item ? { column: item.column, index: itemsIn(board, item.column).indexOf(id) } : null;
}

/** The drop area of a place: a card's slot, or the column's own area. */
export function dropIdOf(board: BoardModel, place: Place): string {
  const slot = place.index === null ? undefined : itemsIn(board, place.column)[place.index];
  return slot ?? columnDropId(place.column);
}

const centre = (rect: ClientRect) => ({ x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 });
const holds = (rect: ClientRect, p: { x: number; y: number }) =>
  p.x >= rect.left && p.x <= rect.left + rect.width && p.y >= rect.top && p.y <= rect.top + rect.height;

/** The column under the drag: under the pointer, else the one holding the dragged card's centre, else the most covered. */
function columnUnder(args: Parameters<CollisionDetection>[0]): Collision | null {
  const columns = args.droppableContainers.filter((c) => String(c.id).startsWith(COLUMN));
  const among = { ...args, droppableContainers: columns };
  if (args.pointerCoordinates) {
    const under = pointerWithin(among)[0];
    if (under) return under;
  }
  const middle = centre(args.collisionRect);
  const holding = columns.find((c) => {
    const rect = args.droppableRects.get(c.id);
    return rect !== undefined && holds(rect, middle);
  });
  if (holding) return { id: holding.id, data: { droppableContainer: holding, value: 0 } };
  return rectIntersection(among)[0] ?? null;
}

/**
 * Columns first: the drag is over the column under it. In its own column, when that column reorders, it is over the
 * nearest card's slot (a new index); anywhere else over the column itself, so another column's cards never shift.
 */
export function boardCollision(board: BoardModel): CollisionDetection {
  return (args) => {
    const hit = columnUnder(args);
    if (!hit) return [];
    const place = placeOf(board, hit.id);
    const column = place && columnOf(board, place.column);
    const item = itemOf(board, String(args.active.id));
    if (!place || !column || !item || item.column !== column.id || !reorders(column)) return [hit];
    const own = new Set(itemsIn(board, column.id));
    const nearest = closestCenter({ ...args, droppableContainers: args.droppableContainers.filter((c) => own.has(String(c.id))) })[0];
    return [nearest ?? hit];
  };
}

/** How far down a column a keyboard-moved card lands: under the head and its note, which stay in sight. */
const BELOW_HEAD = 96;

/**
 * Where the dragged card goes for a place: centred on a card's slot; in a column, centred across it and under its head
 * (centred down a column shorter than the card), so its centre is inside the column and the drop note shows.
 */
export function coordinatesFor(target: ClientRect, dragged: ClientRect, place: Place): { x: number; y: number } {
  const x = target.left + (target.width - dragged.width) / 2;
  const room = target.height - dragged.height;
  const y = place.index !== null || room <= 0 ? target.top + room / 2 : target.top + Math.min(BELOW_HEAD, room);
  return { x, y };
}

/** The keyboard's moves (`keyboardStep`), turned into the coordinates the library moves the dragged card to. */
export function boardKeyboard(board: BoardModel): KeyboardCoordinateGetter {
  return (event, { active, context }) => {
    if (!MOVE_KEYS.includes(event.code)) return undefined;
    event.preventDefault();
    const itemId = String(active);
    const current = placeOf(board, context.over?.id) ?? homeOf(board, itemId);
    const next = keyboardStep(board, itemId, current, event.code as MoveKey);
    const target = next && context.droppableRects.get(dropIdOf(board, next));
    if (!next || !target || !context.collisionRect) return undefined;
    return coordinatesFor(target, context.collisionRect, next);
  };
}
