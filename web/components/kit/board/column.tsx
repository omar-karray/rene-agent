"use client";

import type { ReactNode } from "react";
import { useDroppable } from "@dnd-kit/core";
import { SortableContext, verticalListSortingStrategy, type SortingStrategy } from "@dnd-kit/sortable";
import { Ban, ChevronDown, ChevronRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { Note } from "../card/note";
import { useBoard } from "./board";
import { columnDropId } from "./dnd";
import { columnOf, columnState, itemsIn, reorders, type ColumnDropState } from "./model";

/*
 * A board column: the drop area (the whole column, its head included), its head slot, a note under the head, its
 * cards. Its looks while a card is dragged (« Board column », page « Boards · Ranked »): at rest the muted fill; over it
 * and taking the card the info wash with a dashed info line and the app's `dropNote`; over it and refusing the card a
 * quieter fill, dashed, and the refusal's words. Folded to its head (« Folded column »): 132 px, its cards not drawn,
 * still a drop target. `scroll`: the column takes its board's height and its cards scroll under the head, the foot
 * staying in view (a board in a frame of fixed height).
 */

/** Each look of a column while a card is dragged (its own column keeps the rest look). */
export const COLUMN_LOOK: Record<ColumnDropState, string> = {
  rest: "border-transparent bg-muted/60",
  home: "border-transparent bg-muted/60",
  accepting: "border-dashed border-info-line bg-info-subtle",
  refusing: "border-dashed border-border bg-muted/30",
};

const FRAME = "flex shrink-0 flex-col rounded-lg border transition-colors motion-reduce:transition-none";
/** Folded: 132 px, its head only; at rest a dashed hairline on a lighter fill. */
const FOLDED = "w-33";
const FOLDED_REST = "border-dashed border-border bg-muted/40";

/** In a column that keeps its order no card shifts: there is no insertion line, the card goes back on a drop. */
const still: SortingStrategy = () => null;

export function BoardColumn({
  id,
  head,
  note,
  dropNote,
  foot,
  folded = false,
  scroll = false,
  className,
  children,
}: {
  id: string;
  /** The column's head: its name, its count, what the app adds (`ColumnHead` draws the kit's). */
  head: ReactNode;
  /** A line under the head at rest. */
  note?: ReactNode;
  /** What a drop here would do, shown while a card it takes is over it. */
  dropNote?: ReactNode;
  /** Under the cards (not drawn folded). */
  foot?: ReactNode;
  /** Folded to its head: its cards are not drawn, it still takes a drop. */
  folded?: boolean;
  /** Its cards scroll inside the column, under its head and above its foot. */
  scroll?: boolean;
  /** The width of an open column (`w-72` by default). */
  className?: string;
  /** Its cards (`BoardItem`), in the order of the board's items. */
  children?: ReactNode;
}) {
  const board = useBoard();
  const { setNodeRef } = useDroppable({ id: columnDropId(id) });
  const state = columnState(board.board, id, board.activeId, board.place);
  const column = columnOf(board.board, id);
  const hint = board.hint?.column === id ? board.hint.text : null;
  const line =
    state === "accepting" && dropNote ? (
      <p className="text-xs leading-4 text-info">{dropNote}</p>
    ) : state === "refusing" && board.overRefusal ? (
      <p className="flex items-start gap-1.5 text-xs leading-4 text-muted-foreground">
        <Ban aria-hidden className="mt-px size-3.5 shrink-0" />
        <span className="min-w-0">{board.overRefusal}</span>
      </p>
    ) : hint ? (
      <Note align="start">{hint}</Note>
    ) : (
      note
    );
  return (
    <section
      ref={setNodeRef}
      aria-label={board.columnName(id)}
      data-slot="board-column"
      data-state={state}
      data-folded={folded || undefined}
      className={cn(
        FRAME,
        scroll && "min-h-0",
        folded ? FOLDED : ["w-72", className],
        folded && state === "rest" ? FOLDED_REST : COLUMN_LOOK[state],
      )}
    >
      <header className={cn("flex flex-col gap-1.5 px-3 pt-2.5", folded ? "pb-2.5" : "pb-2")}>
        {head}
        {line ? <div data-slot="board-column-note">{line}</div> : null}
      </header>
      {folded ? null : (
        <SortableContext id={id} items={itemsIn(board.board, id)} strategy={column && reorders(column) ? verticalListSortingStrategy : still}>
          <ul
            data-slot="board-column-cards"
            className={cn("flex min-h-16 flex-1 flex-col gap-2 px-2 pb-2", scroll && "scroll-thin min-h-0 overflow-y-auto pt-1")}
          >
            {children}
          </ul>
        </SortableContext>
      )}
      {foot && !folded ? <footer className="px-2 pb-2">{foot}</footer> : null}
    </section>
  );
}

/**
 * The kit's column head: the fold control when the column folds, its name, its count (mono) and an aside on the right
 * (mono 11: points, a budget), then what the app adds under (a meter). Folded: the name wraps on two lines, the count
 * under it, the aside and the extra not drawn.
 */
export function ColumnHead({
  title,
  count,
  aside,
  fold,
  children,
}: {
  title: ReactNode;
  count?: ReactNode;
  aside?: ReactNode;
  /** The fold control: its state, its words (the app's « Fold » / « Show »), what it does. */
  fold?: { folded: boolean; label: string; onToggle: () => void };
  children?: ReactNode;
}) {
  const folded = fold?.folded ?? false;
  const toggle = fold ? (
    <Button
      type="button"
      variant="ghost"
      size="icon-xs"
      aria-label={fold.label}
      aria-expanded={!folded}
      onClick={fold.onToggle}
      className="-ml-1 text-muted-foreground"
    >
      {folded ? <ChevronRight aria-hidden /> : <ChevronDown aria-hidden />}
    </Button>
  ) : null;
  const countMark = count != null ? <span className="font-mono text-[11px] leading-4 text-muted-foreground tabular-nums">{count}</span> : null;
  if (folded) {
    return (
      <div data-slot="column-head" className="flex flex-col gap-1">
        <div className="flex items-start gap-1">
          {toggle}
          <h3 className="line-clamp-2 min-w-0 pt-0.5 text-xs leading-4 font-medium">{title}</h3>
        </div>
        {countMark}
      </div>
    );
  }
  return (
    <div data-slot="column-head" className="flex flex-col gap-1.5">
      <div className="flex min-h-6 items-center gap-1.5">
        {toggle}
        <h3 className="min-w-0 truncate text-sm font-medium">{title}</h3>
        {countMark}
        {aside != null ? <span className="ml-auto font-mono text-[11px] leading-4 text-muted-foreground tabular-nums">{aside}</span> : null}
      </div>
      {children}
    </div>
  );
}
