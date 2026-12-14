"use client";

import { useMemo, useState } from "react";
import { Board } from "@/components/kit/board/board";
import { BoardColumn, ColumnHead } from "@/components/kit/board/column";
import { BoardItem, GhostSlot } from "@/components/kit/board/item";
import { itemsIn, NO_REORDER, type BoardColumnModel, type BoardItemModel, type BoardWords, type DropOutcome } from "@/components/kit/board/model";
import { Tag } from "@/components/kit/panel/tag";
import { Button } from "@/components/ui/button";

/*
 * The look page's sample app: invented cards on four columns, the app's side of the kit board. It owns the items and
 * their order; a reorder is applied at once (a pending move with it), a move to another column becomes a pending change (the card shows in
 * its new column with the moved look, a ghost slot where it was) the person applies or discards, as a product would
 * open its what-if. English words, the console's language (ADR-025).
 */

type Reason = "no-bugs";
type Card = { key: string; title: string };

const CARDS: Record<string, Card> = {
  a: { key: "ITEM-1", title: "Élément A" },
  b: { key: "ITEM-2", title: "Élément B" },
  c: { key: "ITEM-3", title: "Élément C" },
  d: { key: "ITEM-4", title: "Élément D" },
  e: { key: "ITEM-5", title: "Élément E" },
  f: { key: "ITEM-6", title: "Élément F" },
  g: { key: "ITEM-7", title: "Élément G" },
  h: { key: "ITEM-8", title: "Élément H" },
};

const START: BoardItemModel[] = [
  { id: "a", column: "inbox" },
  { id: "b", column: "inbox", group: "bug" },
  { id: "c", column: "inbox" },
  { id: "d", column: "next" },
  { id: "e", column: "next" },
  { id: "f", column: "done" },
  { id: "g", column: "later" },
  { id: "h", column: "later" },
];

const COLUMNS: BoardColumnModel<Reason>[] = [
  { id: "inbox" },
  { id: "next", reorder: false },
  { id: "done", accepts: (item) => (item.group === "bug" ? "no-bugs" : true) },
  { id: "later" },
];

const NAMES: Record<string, string> = { inbox: "Inbox", next: "Next", done: "Done", later: "Later" };

const WORDS: BoardWords<Reason> = {
  roleDescription: "draggable card",
  instructions:
    "To pick up a card, press Space. Arrow keys move it: left and right between columns, up and down inside a column " +
    "that reorders. Space or Enter drops it, Escape puts it back.",
  itemName: (item) => CARDS[item.id]?.title ?? item.id,
  columnName: (column) => NAMES[column.id] ?? column.id,
  refusal: (reason, _item, column) =>
    reason === NO_REORDER
      ? `${NAMES[column.id]} keeps its own order: drop the card on another column to propose a move.`
      : "Done takes no bugs: fix the bug first.",
  pickedUp: (at) => `Picked up ${at.item}, position ${at.position} of ${at.total} in ${at.column}.`,
  overPosition: (at) => `${at.item} is at position ${at.position} of ${at.total} in ${at.column}.`,
  overColumn: (item, column) => `${item} is over ${column}. Drop to propose the move.`,
  overRefused: (item, column, refusal) => `${item} is over ${column}, which refuses it. ${refusal}`,
  moved: (item, from, to) => `${item} dropped on ${to}: its move from ${from} is proposed.`,
  reordered: (at) => `${at.item} dropped at position ${at.position} of ${at.total} in ${at.column}.`,
  refused: (item, refusal) => `${item} went back. ${refusal}`,
  cancelled: (at) => `${at.item} went back to position ${at.position} of ${at.total} in ${at.column}.`,
};

type Pending = { itemId: string; from: string; to: string; index: number };

/** The items as shown: the pending move applied (the card at the end of its new column). */
function shown(items: BoardItemModel[], pending: Pending | null): BoardItemModel[] {
  if (!pending) return items;
  const moved = items.find((i) => i.id === pending.itemId);
  if (!moved) return items;
  return [...items.filter((i) => i.id !== pending.itemId), { ...moved, column: pending.to }];
}

/** A reorder inside one column, the other columns' order kept. */
function reorder(items: BoardItemModel[], column: string, from: number, to: number): BoardItemModel[] {
  const ids = itemsIn({ columns: COLUMNS, items }, column);
  const [taken] = ids.splice(from, 1);
  ids.splice(to, 0, taken);
  const rest = items.filter((i) => i.column !== column);
  return [...rest, ...ids.map((id) => items.find((i) => i.id === id) as BoardItemModel)];
}

function SampleCard({ id, group }: { id: string; group?: string }) {
  const card = CARDS[id];
  return (
    <article className="flex flex-col gap-1.5 rounded-lg border bg-background p-3 group-data-[moved]/board-item:border-info-line group-data-[moved]/board-item:bg-info-subtle">
      <div className="flex items-center gap-2">
        <span className="font-mono text-[11px] text-info">{card.key}</span>
        {group === "bug" ? (
          <Tag tone="attention" className="ml-auto">
            bug
          </Tag>
        ) : null}
      </div>
      <p className="text-sm">{card.title}</p>
    </article>
  );
}

export function SampleBoard() {
  const [items, setItems] = useState(START);
  const [pending, setPending] = useState<Pending | null>(null);
  const [folded, setFolded] = useState(true);
  const [last, setLast] = useState<DropOutcome<Reason> | null>(null);
  const board = useMemo(() => shown(items, pending), [items, pending]);

  const onDrop = (outcome: DropOutcome<Reason>) => {
    setLast(outcome);
    if (outcome.kind === "reordered") {
      setItems((now) => reorder(shown(now, pending), outcome.column, outcome.from, outcome.to));
      setPending(null);
    }
    if (outcome.kind === "moved") {
      const original = items.find((i) => i.id === outcome.itemId);
      const from = original?.column ?? outcome.from;
      // Back to its own column: the pending move is withdrawn; elsewhere it replaces any other.
      if (from === outcome.to) setPending(null);
      else setPending({ itemId: outcome.itemId, from, to: outcome.to, index: itemsIn({ columns: COLUMNS, items }, from).indexOf(outcome.itemId) });
    }
  };

  const ghost = (column: string, index: number) =>
    pending && pending.from === column && pending.index === index ? (
      <GhostSlot key="ghost">
        {CARDS[pending.itemId].key} was here · {pending.index + 1}
      </GhostSlot>
    ) : null;

  const cards = (column: string) => {
    const ids = itemsIn({ columns: COLUMNS, items: board }, column);
    const out = ids.flatMap((id, index) => [
      ghost(column, index),
      <BoardItem key={id} id={id} moved={pending?.itemId === id}>
        <SampleCard id={id} group={board.find((i) => i.id === id)?.group} />
      </BoardItem>,
    ]);
    return [...out, ghost(column, ids.length)];
  };

  const count = (column: string) => itemsIn({ columns: COLUMNS, items: board }, column).length;

  return (
    <div className="flex flex-col gap-4">
      <Board
        columns={COLUMNS}
        items={board}
        words={WORDS}
        onDrop={onDrop}
        overlay={(i) => <SampleCard id={i.id} group={i.group} />}
        className="min-h-[420px]"
      >
        <BoardColumn id="inbox" head={<ColumnHead title="Inbox" count={count("inbox")} aside="reorders" />}>
          {cards("inbox")}
        </BoardColumn>
        <BoardColumn
          id="next"
          head={<ColumnHead title="Next" count={count("next")} aside="its own order" />}
          note={<span className="text-xs text-muted-foreground">Ranked by code: a drop here proposes a move.</span>}
          dropNote={"Drop: propose «\u00a0Move to Next\u00a0»"}
        >
          {cards("next")}
        </BoardColumn>
        <BoardColumn
          id="done"
          head={<ColumnHead title="Done" count={count("done")} aside="no bugs" />}
          dropNote={"Drop: propose «\u00a0Mark as done\u00a0»"}
        >
          {cards("done")}
        </BoardColumn>
        <BoardColumn
          id="later"
          folded={folded}
          head={
            <ColumnHead
              title="Later"
              count={folded ? `${count("later")} items` : count("later")}
              fold={{ folded, label: folded ? "Show Later" : "Fold Later", onToggle: () => setFolded((f) => !f) }}
            />
          }
          dropNote={folded ? "Drop: propose «\u00a0Later\u00a0»" : "Drop: propose «\u00a0Move to Later\u00a0»"}
        >
          {cards("later")}
        </BoardColumn>
      </Board>

      {pending ? (
        <div data-slot="pending" className="flex items-center gap-3 rounded-lg border border-dashed border-info-line bg-info-subtle px-3 py-2 text-sm">
          <span>
            Proposed: <span className="font-mono text-[11px] text-info">{CARDS[pending.itemId].key}</span> {NAMES[pending.from]} →{" "}
            {NAMES[pending.to]}
          </span>
          <span className="ml-auto flex gap-2">
            <Button
              size="xs"
              onClick={() => {
                setItems((now) => shown(now, pending));
                setPending(null);
              }}
            >
              Apply
            </Button>
            <Button size="xs" variant="outline" onClick={() => setPending(null)}>
              Discard
            </Button>
          </span>
        </div>
      ) : null}

      <p data-slot="last-drop" className="font-mono text-[11px] text-muted-foreground">
        onDrop · {last ? JSON.stringify(last) : "nothing dropped yet"}
      </p>
    </div>
  );
}
