/**
 * The kit board's model (ADR-124): what a board holds, what a drop means, what a column takes, where a keyboard move
 * goes and what a screen reader hears. Pure, no React and no drag library, so `node --test` reads it and the app's
 * rules are tested without a browser.
 *
 * The board is controlled: the app owns the items and their order, the board reads them and reports what a drop
 * means (`DropOutcome`). Nothing moves by itself: a drop on another column is an intent the app decides on, a drop in
 * the same column is a new index the app may take, or a refusal when the column keeps its own order (`reorder: false`).
 * Every word comes from the app (`BoardWords`): the kit names no product and says nothing of its own.
 */

/** An item on the board: its id, the column it sits in, and an optional group the app's rules read (a kind of card). */
export type BoardItemModel = { id: string; column: string; group?: string };

/**
 * A column: its id, what it takes (the app's predicate: `true`, or the reason key it refuses with) and whether a card
 * may change place inside it (`reorder`, on by default).
 */
export type BoardColumnModel<R extends string = string> = {
  id: string;
  accepts?: (item: BoardItemModel) => true | R;
  reorder?: boolean;
};

/** The board: its columns left to right, its items in the app's order (a column's cards are its items in this order). */
export type BoardModel<R extends string = string> = {
  columns: readonly BoardColumnModel<R>[];
  items: readonly BoardItemModel[];
};

/** The kit's own refusal: a drop inside a column that keeps its own order. */
export const NO_REORDER = "no-reorder";

/** Why a drop was refused: the app's reason key, or the kit's `NO_REORDER`. */
export type Refusal<R extends string> = R | typeof NO_REORDER;

/** What a column says of an item: it takes it, or it refuses it with a reason. */
export type Verdict<R extends string> = { ok: true } | { ok: false; reason: R };

/** Where a dragged card is: over a column (`index` null) or over a new index in its own column. */
export type Place = { column: string; index: number | null };

/**
 * What a drop means. `moved`: another column took it, an intent the app decides on (nothing moved yet). `reordered`:
 * a new index in its own column. `refused`: a column refused it, or its own column keeps its order; the card goes back.
 * `cancelled`: Escape, a drop outside every column, or back where it was.
 */
export type DropOutcome<R extends string = string> =
  | { kind: "moved"; itemId: string; from: string; to: string }
  | { kind: "reordered"; itemId: string; column: string; from: number; to: number }
  | { kind: "refused"; itemId: string; from: string; to: string; reason: Refusal<R> }
  | { kind: "cancelled"; itemId: string; from: string };

/** A column's look while a card is dragged: `rest`, the card's own column (`home`), or over it and taking or refusing it. */
export type ColumnDropState = "rest" | "home" | "accepting" | "refusing";

/** Where an item is, in words: its name, its column's name, its position (from 1) and the column's count. */
export type Spot = { item: string; column: string; position: number; total: number };

/**
 * Every word the board shows or announces, from the app (a product's dictionary, the console's English, …).
 * `refusal` is the hint a refused drop shows (and the over-refusing column's line); the rest is read aloud.
 */
export type BoardWords<R extends string = string> = {
  /** A card's `aria-roledescription` (« draggable card »). */
  roleDescription: string;
  /** How to drag with the keyboard, read when a card takes the focus. */
  instructions: string;
  itemName: (item: BoardItemModel) => string;
  columnName: (column: BoardColumnModel<R>) => string;
  /** Why a drop is refused, as the hint shows it. */
  refusal: (reason: Refusal<R>, item: BoardItemModel, column: BoardColumnModel<R>) => string;
  pickedUp: (at: Spot) => string;
  /** Over a new place in its own column. */
  overPosition: (at: Spot) => string;
  /** Over another column that takes it. */
  overColumn: (item: string, column: string) => string;
  /** Over a column that refuses it, with the refusal's words. */
  overRefused: (item: string, column: string, refusal: string) => string;
  moved: (item: string, from: string, to: string) => string;
  reordered: (at: Spot) => string;
  refused: (item: string, refusal: string) => string;
  cancelled: (at: Spot) => string;
};

export function itemOf<R extends string>(board: BoardModel<R>, id: string): BoardItemModel | undefined {
  return board.items.find((item) => item.id === id);
}

export function columnOf<R extends string>(board: BoardModel<R>, id: string): BoardColumnModel<R> | undefined {
  return board.columns.find((column) => column.id === id);
}

/** A column's cards, in the app's order. */
export function itemsIn<R extends string>(board: BoardModel<R>, column: string): string[] {
  return board.items.filter((item) => item.column === column).map((item) => item.id);
}

export const reorders = (column: BoardColumnModel<string>) => column.reorder !== false;

/** Whether a column takes an item: its own column always does; another one asks the app's predicate. */
export function canDrop<R extends string>(item: BoardItemModel, column: BoardColumnModel<R>): Verdict<R> {
  if (item.column === column.id || !column.accepts) return { ok: true };
  const verdict = column.accepts(item);
  return verdict === true ? { ok: true } : { ok: false, reason: verdict };
}

/** What dropping `itemId` at `place` means (null: outside every column). */
export function dropOutcome<R extends string>(board: BoardModel<R>, itemId: string, place: Place | null): DropOutcome<R> {
  const item = itemOf(board, itemId);
  if (!item) throw new Error(`no item ${itemId} on the board`);
  const from = item.column;
  const target = place && columnOf(board, place.column);
  if (!target) return { kind: "cancelled", itemId, from };
  if (target.id !== from) {
    const verdict = canDrop(item, target);
    return verdict.ok
      ? { kind: "moved", itemId, from, to: target.id }
      : { kind: "refused", itemId, from, to: target.id, reason: verdict.reason };
  }
  if (!reorders(target)) return { kind: "refused", itemId, from, to: from, reason: NO_REORDER };
  const old = itemsIn(board, from).indexOf(itemId);
  const to = place.index;
  if (to === null || to === old) return { kind: "cancelled", itemId, from };
  return { kind: "reordered", itemId, column: from, from: old, to };
}

/** A column's look while `activeId` is dragged over `place` (nothing dragged: rest). */
export function columnState<R extends string>(
  board: BoardModel<R>,
  columnId: string,
  activeId: string | null,
  place: Place | null,
): ColumnDropState {
  const item = activeId === null ? undefined : itemOf(board, activeId);
  if (!item) return "rest";
  if (item.column === columnId) return "home";
  const column = columnOf(board, columnId);
  if (!column || place?.column !== columnId) return "rest";
  return canDrop(item, column).ok ? "accepting" : "refusing";
}

/** Where an item sits now: its column and its index there. */
export function homeOf<R extends string>(board: BoardModel<R>, itemId: string): Place {
  const item = itemOf(board, itemId);
  if (!item) throw new Error(`no item ${itemId} on the board`);
  return { column: item.column, index: itemsIn(board, item.column).indexOf(itemId) };
}

/**
 * Whether two places are the same for `itemId`: its own column over no index, or over its own index, or anywhere in it
 * when it keeps its order, is its own place.
 */
export function samePlace<R extends string>(board: BoardModel<R>, itemId: string, a: Place | null, b: Place | null): boolean {
  if (!a || !b) return a === b;
  const home = homeOf(board, itemId);
  const column = columnOf(board, home.column);
  const atHome = (p: Place) => p.column === home.column && (p.index === null || p.index === home.index || !column || !reorders(column));
  if (atHome(a) || atHome(b)) return atHome(a) && atHome(b);
  return a.column === b.column && a.index === b.index;
}

/** The keys a keyboard drag moves with (the drag library's codes). */
export type MoveKey = "ArrowLeft" | "ArrowRight" | "ArrowUp" | "ArrowDown";

/**
 * Where a keyboard move goes from `current`: ← → to the column beside (folded or refusing ones too: the person hears
 * why), back on its own column at its own place; ↑ ↓ to the index above or below, only in its own column when that
 * column reorders. Null: no move (an edge, or a column without order).
 */
export function keyboardStep<R extends string>(board: BoardModel<R>, itemId: string, current: Place, key: MoveKey): Place | null {
  const home = homeOf(board, itemId);
  if (key === "ArrowLeft" || key === "ArrowRight") {
    const at = board.columns.findIndex((c) => c.id === current.column);
    const next = board.columns[at + (key === "ArrowRight" ? 1 : -1)];
    if (at < 0 || !next) return null;
    return next.id === home.column ? home : { column: next.id, index: null };
  }
  const column = columnOf(board, current.column);
  if (!column || column.id !== home.column || !reorders(column)) return null;
  const count = itemsIn(board, column.id).length;
  const index = (current.index ?? home.index ?? 0) + (key === "ArrowDown" ? 1 : -1);
  return index < 0 || index >= count ? null : { column: column.id, index };
}

/** The screen-reader lines of a drag, built from the app's words: pick-up, over, drop, cancel. */
export function announcer<R extends string>(board: BoardModel<R>, words: BoardWords<R>) {
  const item = (id: string) => {
    const found = itemOf(board, id);
    if (!found) throw new Error(`no item ${id} on the board`);
    return found;
  };
  const column = (id: string) => {
    const found = columnOf(board, id);
    if (!found) throw new Error(`no column ${id} on the board`);
    return found;
  };
  const spot = (itemId: string, columnId: string, index: number): Spot => ({
    item: words.itemName(item(itemId)),
    column: words.columnName(column(columnId)),
    position: index + 1,
    total: itemsIn(board, columnId).length,
  });
  const homeSpot = (itemId: string) => {
    const home = homeOf(board, itemId);
    return spot(itemId, home.column, home.index ?? 0);
  };
  const refusal = (itemId: string, columnId: string, reason: Refusal<R>) => words.refusal(reason, item(itemId), column(columnId));

  return {
    pickedUp: (itemId: string) => words.pickedUp(homeSpot(itemId)),
    /**
     * Over `place`, coming from `previous` (at pick-up, its own place); undefined when there is nothing new to say: over
     * no column, or still over the same place. Back over its own place, it says so (its position again).
     */
    over(itemId: string, place: Place | null, previous: Place | null): string | undefined {
      if (!place || samePlace(board, itemId, place, previous)) return undefined;
      const outcome = dropOutcome(board, itemId, place);
      const name = words.itemName(item(itemId));
      const target = words.columnName(column(place.column));
      switch (outcome.kind) {
        case "moved":
          return words.overColumn(name, target);
        case "reordered":
          return words.overPosition(spot(itemId, place.column, outcome.to));
        case "refused":
          if (outcome.reason !== NO_REORDER) return words.overRefused(name, target, refusal(itemId, place.column, outcome.reason));
          return words.overPosition(homeSpot(itemId));
        case "cancelled":
          return words.overPosition(homeSpot(itemId));
      }
    },
    dropped(outcome: DropOutcome<R>): string {
      switch (outcome.kind) {
        case "moved":
          return words.moved(words.itemName(item(outcome.itemId)), words.columnName(column(outcome.from)), words.columnName(column(outcome.to)));
        case "reordered":
          return words.reordered(spot(outcome.itemId, outcome.column, outcome.to));
        case "refused":
          return words.refused(words.itemName(item(outcome.itemId)), refusal(outcome.itemId, outcome.to, outcome.reason));
        case "cancelled":
          return words.cancelled(homeSpot(outcome.itemId));
      }
    },
  };
}
