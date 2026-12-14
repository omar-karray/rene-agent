"use client";

import { createContext, useContext, type HTMLAttributes, type KeyboardEvent, type ReactNode } from "react";
import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { GripVertical } from "lucide-react";

import { cn } from "@/lib/utils";
import { useBoard } from "./board";

/*
 * A card on the board: the app's card wrapped in what drags it. The whole card drags (`drag="card"`, the default) or
 * only its handle (`drag="handle"`, a `BoardHandle` the app places in its card). The part that drags is a button for
 * assistive tech: its name is the app's item name, its role description the app's words, the keyboard instructions
 * read when it takes the focus. While dragged, the card stays in its place, faded (the lifted copy follows the pointer).
 * `moved`: the look of a card a pending change moved (« Ranked card · Moved »): a dashed info line around it, and
 * `data-moved` for the app's card to take the info wash (`group-data-[moved]/board-item:bg-info-subtle`).
 * `onOpen`: what a click (one that did not drag) or Enter on the part that drags does, when the card opens something
 * (a side panel, a page). Enter never picks a card up (`BOARD_KEYS`), so it stays the card's; a click on a control
 * inside the card (a button, a link) is the control's.
 */

type OpenEvent = { target: EventTarget | null; currentTarget: EventTarget | null };

/** A click or a key from a control inside the card belongs to that control, not to the card. */
const fromControl = (event: OpenEvent) =>
  typeof Element !== "undefined" &&
  event.target instanceof Element &&
  event.target !== event.currentTarget &&
  event.target.closest("button, a, input, textarea, select, [role='dialog']") !== null;

/**
 * The part that drags, opening its card: a click while no card is dragged, Enter while it is not itself dragged (the
 * library's own key handler runs first: Space still picks up, Enter drops a dragged card). Not from a control inside.
 */
export function cardOpener(
  onOpen: () => void,
  state: { dragging: boolean; isDragging: boolean },
  libraryKeyDown?: (event: KeyboardEvent) => void,
) {
  return {
    onClick: (event: OpenEvent) => {
      if (!state.dragging && !fromControl(event)) onOpen();
    },
    onKeyDown: (event: KeyboardEvent) => {
      libraryKeyDown?.(event);
      if (event.key === "Enter" && !state.dragging && !state.isDragging && !event.defaultPrevented && !fromControl(event)) onOpen();
    },
  };
}

/** The focus ring of the part that drags (the kit's buttons' ring). */
export const ITEM_FOCUS = "outline-none focus-visible:ring-3 focus-visible:ring-ring/50";
/** The moved look: a dashed info line just outside the card. */
export const ITEM_MOVED = "outline-1 outline-offset-2 outline-dashed outline-info-line";

type Grip = HTMLAttributes<HTMLElement> & { ref: (node: HTMLElement | null) => void };

const HandleContext = createContext<Grip | null>(null);

export function BoardItem({
  id,
  drag = "card",
  moved = false,
  onOpen,
  className,
  children,
}: {
  id: string;
  /** What drags: the whole card, or only the `BoardHandle` inside it. */
  drag?: "card" | "handle";
  /** A pending change moved it (the app's what-if): the moved look. */
  moved?: boolean;
  /** A click that did not drag, or Enter on the part that drags: the app opens the card. */
  onOpen?: () => void;
  className?: string;
  children: ReactNode;
}) {
  const board = useBoard();
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, transition, isDragging } = useSortable({
    id,
    attributes: { roleDescription: board.roleDescription },
    transition: board.reduced ? null : undefined,
  });
  const libraryKeyDown = listeners?.onKeyDown as ((event: KeyboardEvent) => void) | undefined;
  const open = onOpen ? cardOpener(onOpen, { dragging: board.activeId !== null, isDragging }, libraryKeyDown) : {};
  const grip: Grip = { ref: setActivatorNodeRef, ...attributes, ...listeners, ...open, "aria-label": board.itemName(id) };
  const whole = drag === "card";
  return (
    <li
      ref={setNodeRef}
      data-slot="board-item"
      data-dragging={isDragging || undefined}
      style={{ transform: CSS.Translate.toString(transform), transition: transition ?? undefined }}
      className={cn("list-none", isDragging && "opacity-40")}
    >
      <HandleContext.Provider value={whole ? null : grip}>
        <div
          {...(whole ? grip : {})}
          data-moved={moved || undefined}
          className={cn(
            "group/board-item rounded-lg",
            whole && ["cursor-grab touch-manipulation", ITEM_FOCUS],
            moved && ITEM_MOVED,
            className,
          )}
        >
          {children}
        </div>
      </HandleContext.Provider>
    </li>
  );
}

/** The handle of a card that drags by its handle (`drag="handle"`): a grip the app places in its card. */
export function BoardHandle({ className }: { className?: string }) {
  const grip = useContext(HandleContext);
  if (!grip) return null;
  const { ref, ...rest } = grip;
  return (
    <span
      ref={ref}
      {...rest}
      data-slot="board-handle"
      className={cn(
        "inline-flex size-6 shrink-0 cursor-grab touch-manipulation items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground",
        ITEM_FOCUS,
        className,
      )}
    >
      <GripVertical aria-hidden className="size-3.5" />
    </span>
  );
}

/**
 * Where a moved card came from, when the app asks for it (a pending change): a 36 px dashed info slot with the app's
 * words in mono (« ITEM-272 was here · 3 »).
 */
export function GhostSlot({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <li
      data-slot="ghost-slot"
      className={cn(
        "flex h-9 list-none items-center rounded-lg border border-dashed border-info-line px-2.5 font-mono text-[11px] leading-[14px] text-info",
        className,
      )}
    >
      {children}
    </li>
  );
}
