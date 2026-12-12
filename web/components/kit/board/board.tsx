"use client";

import {
  createContext,
  useContext,
  useId,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";
import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  MouseSensor,
  TouchSensor,
  useSensor,
  useSensors,
  type Announcements,
  type DragEndEvent,
  type DragOverEvent,
  type DragStartEvent,
} from "@dnd-kit/core";

import { cn } from "@/lib/utils";
import { BOARD_KEYS, boardCollision, boardKeyboard, placeOf } from "./dnd";
import {
  announcer,
  columnOf,
  dropOutcome,
  homeOf,
  itemOf,
  type BoardColumnModel,
  type BoardItemModel,
  type BoardModel,
  type BoardWords,
  type DropOutcome,
  type Place,
} from "./model";

/*
 * The kit board (ADR-124): columns of cards a person drags with a mouse, a finger or the keyboard, on `@dnd-kit/core`.
 * Controlled: the app passes the columns and the items in its order and gets each drop's meaning (`onDrop`); the board
 * keeps no order of its own, only the drag in progress and the last refusal's hint. Every word is the app's.
 *
 *   <Board columns items words overlay onDrop>
 *     <BoardColumn id head note dropNote>  <BoardItem id> the app's card </BoardItem> …  </BoardColumn> …
 *   </Board>
 *
 * A column's cards are drawn by the app in the order of `items`. Mouse: a 6 px move starts a drag (a click still opens
 * the card); touch: a 180 ms press; keyboard: Space picks up, ← → go column to column, ↑ ↓ change place where the column
 * reorders, Space or Enter drops, Escape puts back. Reduced motion: no drop animation, no sliding.
 */

/** What a column and a card read from their board. */
type BoardState = {
  board: BoardModel;
  /** The dragged card and the place it is over. */
  activeId: string | null;
  place: Place | null;
  /** The refusal's words while the dragged card is over a column that refuses it. */
  overRefusal: string | null;
  /** The last refused drop's hint, in the column the card went back to, until the next pick-up. */
  hint: { column: string; text: string } | null;
  roleDescription: string;
  itemName: (id: string) => string;
  columnName: (id: string) => string;
  reduced: boolean;
};

const BoardContext = createContext<BoardState | null>(null);

export function useBoard(): BoardState {
  const state = useContext(BoardContext);
  if (!state) throw new Error("a board column or card outside its <Board>");
  return state;
}

const MOTION = "(prefers-reduced-motion: reduce)";
const subscribeMotion = (change: () => void) => {
  const query = window.matchMedia(MOTION);
  query.addEventListener("change", change);
  return () => query.removeEventListener("change", change);
};

/** Whether the person asked for less motion (the server assumes not). */
export function useReducedMotion(): boolean {
  return useSyncExternalStore(subscribeMotion, () => window.matchMedia(MOTION).matches, () => false);
}

/** The lifted card: the app's card on a raised shadow and a hairline ring, never tilted. */
export const LIFTED = "cursor-grabbing rounded-lg shadow-lg ring-1 ring-ring/40";

export type BoardProps<R extends string> = {
  columns: readonly BoardColumnModel<R>[];
  /** The items in the app's order: a column's cards are its items in this order. */
  items: readonly BoardItemModel[];
  words: BoardWords<R>;
  /** The app's card for the dragged item, drawn lifted under the pointer. */
  overlay: (item: BoardItemModel) => ReactNode;
  /** Every drop's meaning: the app decides (a move is an intent, a reorder a new index; nothing moved by itself). */
  onDrop: (outcome: DropOutcome<R>) => void;
  className?: string;
  children: ReactNode;
};

export function Board<R extends string>({ columns, items, words, overlay, onDrop, className, children }: BoardProps<R>) {
  const board = useMemo<BoardModel<R>>(() => ({ columns, items }), [columns, items]);
  const collision = useMemo(() => boardCollision(board), [board]);
  const coordinateGetter = useMemo(() => boardKeyboard(board), [board]);
  const sensors = useSensors(
    useSensor(MouseSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 180, tolerance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter, keyboardCodes: BOARD_KEYS }),
  );
  const reduced = useReducedMotion();
  const id = useId();
  const [drag, setDrag] = useState<{ itemId: string; place: Place | null } | null>(null);
  const [hint, setHint] = useState<BoardState["hint"]>(null);

  const say = useMemo(() => announcer(board, words), [board, words]);
  // The place last announced, so a move back to it says nothing twice; reset at each pick-up.
  const heard = useRef<Place | null>(null);
  const announcements = useMemo<Announcements>(
    () => ({
      onDragStart: ({ active }) => {
        heard.current = homeOf(board, String(active.id));
        return say.pickedUp(String(active.id));
      },
      onDragOver: ({ active, over }) => {
        const place = placeOf(board, over?.id);
        const line = say.over(String(active.id), place, heard.current);
        if (place) heard.current = place;
        return line;
      },
      onDragEnd: ({ active, over }) => say.dropped(dropOutcome(board, String(active.id), placeOf(board, over?.id))),
      onDragCancel: ({ active }) => say.dropped(dropOutcome(board, String(active.id), null)),
    }),
    [board, say],
  );

  const refusalOf = (outcome: DropOutcome<R>) => {
    if (outcome.kind !== "refused") return null;
    const item = itemOf(board, outcome.itemId);
    const column = columnOf(board, outcome.to);
    return item && column ? words.refusal(outcome.reason, item, column) : null;
  };

  const finish = (itemId: string, place: Place | null) => {
    const outcome = dropOutcome(board, itemId, place);
    const refusal = refusalOf(outcome);
    setDrag(null);
    setHint(outcome.kind === "refused" && refusal !== null ? { column: outcome.from, text: refusal } : null);
    onDrop(outcome);
  };

  const active = drag && itemOf(board, drag.itemId);
  const overOutcome = drag && drag.place ? dropOutcome(board, drag.itemId, drag.place) : null;
  const state: BoardState = {
    board,
    activeId: drag?.itemId ?? null,
    place: drag?.place ?? null,
    overRefusal: overOutcome && overOutcome.kind === "refused" && overOutcome.to !== overOutcome.from ? refusalOf(overOutcome) : null,
    hint,
    roleDescription: words.roleDescription,
    itemName: (id) => {
      const item = itemOf(board, id);
      return item ? words.itemName(item) : id;
    },
    columnName: (id) => {
      const column = columnOf(board, id);
      return column ? words.columnName(column) : id;
    },
    reduced,
  };

  return (
    <DndContext
      id={id}
      sensors={sensors}
      collisionDetection={collision}
      accessibility={{ announcements, screenReaderInstructions: { draggable: words.instructions } }}
      onDragStart={({ active: a }: DragStartEvent) => {
        setHint(null);
        setDrag({ itemId: String(a.id), place: homeOf(board, String(a.id)) });
      }}
      onDragOver={({ active: a, over }: DragOverEvent) => setDrag({ itemId: String(a.id), place: placeOf(board, over?.id) })}
      onDragEnd={({ active: a, over }: DragEndEvent) => finish(String(a.id), placeOf(board, over?.id))}
      onDragCancel={({ active: a }) => finish(String(a.id), null)}
    >
      <BoardContext.Provider value={state}>
        <div data-slot="board" className={cn("flex items-stretch gap-3 overflow-x-auto pb-1", className)}>
          {children}
        </div>
      </BoardContext.Provider>
      <DragOverlay dropAnimation={reduced ? null : undefined}>
        {active ? <div className={LIFTED}>{overlay(active)}</div> : null}
      </DragOverlay>
    </DndContext>
  );
}
