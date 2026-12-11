"use client";

import { type DragEvent } from "react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ofSet } from "@/lib/bench-activity";
import { cn } from "@/lib/utils";
import { ActivityDot, useBenchActivity } from "../activity";
import { BENCH } from "../dictionary";
import { setName, TITLE_CHARS, type DraftSummary, type SetSummary } from "./api";
import { InlineName } from "./inline-name";
import { DRAG_TYPE, dragged, sourceOf } from "./manager-model";

/*
 * The manager's right pane rows (round 7): a tick, the name, its questions, where it came from, its date; on hover or
 * focus (and always on the chosen row), its actions in words: « Open », « Edit », and « ⋯ » (Duplicate, Move to…,
 * Rename, Record its session for a conversation's set, Delete…). The lead's sets have no tick and no menu: « Open »
 * and « Duplicate » only. A row of the PO's is dragged onto a folder of the left pane (with every ticked row when it
 * is ticked itself). A click chooses the row (the footer's « Open in workbench »), a double-click opens it.
 */

const W = BENCH.sets.manager;
const DAY = BENCH.sets.card.day;
/** The columns, shared by the header and every row: tick, name, questions, source, created. The actions float over
 * the source and the date on hover or focus, so the name keeps its width. */
export const COLUMNS = "relative grid grid-cols-[1.25rem_minmax(0,1fr)_4.5rem_6.5rem_4rem] items-center gap-x-3";
const ACTIONS =
  "pointer-events-none absolute inset-y-0 right-2 flex items-center justify-end gap-0.5 bg-muted pl-1 opacity-0 before:absolute before:inset-y-0 before:-left-6 before:w-6 before:bg-linear-to-r before:from-transparent before:to-muted transition-opacity group-hover/row:pointer-events-auto group-hover/row:opacity-100 group-focus-within/row:pointer-events-auto group-focus-within/row:opacity-100";
const CHIP = "inline-block rounded border px-1.5 py-px text-[11px] leading-tight text-muted-foreground";

export type RowActions = {
  open: (s: SetSummary) => void;
  edit: (s: SetSummary) => void;
  duplicate: (s: SetSummary) => void;
  moveTo: (ids: string[]) => void;
  rename: (s: SetSummary, title: string) => void;
  record: (s: SetSummary) => void;
  remove: (sets: SetSummary[]) => void;
};

export function HeaderRow({ allTicked, someTicked, canTick, onTickAll }: { allTicked: boolean; someTicked: boolean; canTick: boolean; onTickAll: () => void }) {
  const C = W.columns;
  return (
    <div className={cn(COLUMNS, "border-b px-4 py-1.5 text-[11px] font-medium text-muted-foreground")} role="row">
      {canTick ? (
        <input
          type="checkbox"
          className="size-3.5 accent-foreground"
          aria-label={W.selectAll}
          checked={allTicked}
          ref={(el) => {
            if (el) el.indeterminate = someTicked && !allTicked;
          }}
          onChange={onTickAll}
        />
      ) : (
        <span aria-hidden />
      )}
      <span>{C.name}</span>
      <span className="text-right">{C.questions}</span>
      <span>{C.source}</span>
      <span>{C.created}</span>
    </div>
  );
}

export function SetRow({
  s,
  inUse,
  chosen,
  ticked,
  allTicked,
  canAct,
  renaming,
  renamePending,
  renameError,
  actions,
  onChoose,
  onTick,
  onRenaming,
}: {
  s: SetSummary;
  inUse: boolean;
  chosen: boolean;
  ticked: boolean;
  /** Every ticked id: a drag of a ticked row carries them all. */
  allTicked: ReadonlySet<string>;
  canAct: boolean;
  renaming: boolean;
  renamePending: boolean;
  renameError: string | null;
  actions: RowActions;
  onChoose: () => void;
  onTick: () => void;
  onRenaming: (on: boolean) => void;
}) {
  const activity = ofSet(useBenchActivity().data ?? [], s.set);
  const name = setName(s);
  const lead = Boolean(s.read_only);
  const source = sourceOf(s);
  const draggable = !lead && canAct && !renaming;
  const onDragStart = (e: DragEvent) => {
    const ids = dragged(s.set, allTicked);
    e.dataTransfer.setData(DRAG_TYPE, JSON.stringify(ids));
    e.dataTransfer.setData("text/plain", ids.join("\n"));
    e.dataTransfer.effectAllowed = "move";
  };
  return (
    <li
      role="row"
      aria-selected={chosen}
      data-set={s.set}
      data-lead={lead || undefined}
      draggable={draggable}
      onDragStart={draggable ? onDragStart : undefined}
      onClick={onChoose}
      onDoubleClick={() => actions.open(s)}
      className={cn(
        COLUMNS,
        "group/row min-h-10 border-b border-border/60 px-4 py-1.5 text-sm transition-colors last:border-b-0",
        chosen || renaming ? "bg-muted" : "hover:bg-muted focus-within:bg-muted",
        draggable && "cursor-grab active:cursor-grabbing",
      )}
    >
      {lead ? (
        <span aria-hidden />
      ) : (
        <input
          type="checkbox"
          className="size-3.5 accent-foreground"
          aria-label={W.select(name)}
          checked={ticked}
          disabled={!canAct}
          onClick={(e) => e.stopPropagation()}
          onChange={onTick}
        />
      )}
      <span className="flex min-w-0 items-center gap-2">
        {renaming ? (
          <InlineName
            value={s.title ?? ""}
            label={W.renameSetLabel(name)}
            maxLength={TITLE_CHARS}
            pending={renamePending}
            error={renameError}
            onSave={(title) => actions.rename(s, title)}
            onCancel={() => onRenaming(false)}
          />
        ) : (
          <>
            <span className="-ml-4 flex w-2 shrink-0 justify-center"><ActivityDot activity={activity} /></span>
            <span lang="fr" className={cn("min-w-0 truncate", (chosen || inUse) && "font-medium")} title={`${name}\n${s.set}`}>
              {name}
            </span>
            {inUse && <span className="shrink-0 text-[11px] text-gen">{W.inUse}</span>}
            {s.superseded && <span className="shrink-0 text-[11px] text-muted-foreground">{W.superseded}</span>}
          </>
        )}
      </span>
      <span className="text-right text-xs text-muted-foreground tabular-nums">{s.questions}</span>
      <span className="min-w-0 truncate text-xs">
        <span className={CHIP} title={lead && s.source ? W.leadVersion(s.source, s.version) : undefined}>
          {W.source[source]}
        </span>
      </span>
      <span className="text-xs text-muted-foreground tabular-nums">{DAY(s.created_at)}</span>
      <span className={cn(ACTIONS, renaming && "hidden")} onClick={(e) => e.stopPropagation()} onDoubleClick={(e) => e.stopPropagation()}>
        <Button type="button" size="xs" variant="ghost" aria-label={W.openSet(name)} onClick={() => actions.open(s)}>
          {W.open}
        </Button>
        {lead ? (
          <Button type="button" size="xs" variant="ghost" aria-label={W.duplicateSet(name)} disabled={!canAct} onClick={() => actions.duplicate(s)}>
            {W.duplicate}
          </Button>
        ) : (
          <>
            <Button type="button" size="xs" variant="ghost" aria-label={W.editSet(name)} onClick={() => actions.edit(s)}>
              {W.edit}
            </Button>
            <DropdownMenu modal={false}>
              <DropdownMenuTrigger asChild>
                <Button type="button" size="xs" variant="ghost" aria-label={W.more(name)} disabled={!canAct} className="px-1.5">
                  ⋯
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="min-w-40">
                <DropdownMenuItem onSelect={() => actions.duplicate(s)}>{W.duplicate}</DropdownMenuItem>
                <DropdownMenuItem onSelect={() => actions.moveTo([s.set])}>{W.moveTo}</DropdownMenuItem>
                <DropdownMenuItem onSelect={() => onRenaming(true)}>{W.renameSet}</DropdownMenuItem>
                {s.thread && <DropdownMenuItem onSelect={() => actions.record(s)}>{W.record}</DropdownMenuItem>}
                <DropdownMenuSeparator />
                <DropdownMenuItem className="text-bad focus:text-bad" onSelect={() => actions.remove([s])}>
                  {W.deleteSet}
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </>
        )}
      </span>
    </li>
  );
}

/** A draft held, not saved yet: its name, its origin, « Open ». */
export function DraftRow({ d, onOpen }: { d: DraftSummary; onOpen: () => void }) {
  const name = d.title ?? d.id;
  return (
    <li role="row" onDoubleClick={onOpen} className={cn(COLUMNS, "group/row min-h-10 border-b border-border/60 px-4 py-1.5 text-sm hover:bg-muted focus-within:bg-muted")}>
      <span aria-hidden />
      <span lang="fr" className="min-w-0 truncate" title={d.id}>
        {name}
      </span>
      <span className="text-right text-xs text-muted-foreground tabular-nums">{d.questions}</span>
      <span className="min-w-0 truncate text-xs">
        <span className={CHIP}>{W.draftRow(BENCH.sets.edit.origin[d.origin] ?? d.origin)}</span>
      </span>
      <span className="text-xs text-muted-foreground tabular-nums">{DAY(d.created_at)}</span>
      <span className={ACTIONS}>
        <Button type="button" size="xs" variant="ghost" aria-label={W.openSet(name)} onClick={onOpen}>
          {W.open}
        </Button>
      </span>
    </li>
  );
}

/** The bar under the rows once something is ticked: « 3 selected · Move to… · Delete… · Clear ». */
export function SelectionBar({ count, onMove, onDelete, onClear }: { count: number; onMove: () => void; onDelete: () => void; onClear: () => void }) {
  if (count === 0) return null;
  return (
    <div role="toolbar" aria-label={W.selected(count)} data-selection-bar className="flex items-center gap-2 border-t bg-muted/40 px-4 py-2 text-sm">
      <span className="font-medium tabular-nums">{W.selected(count)}</span>
      <span className="text-muted-foreground" aria-hidden>
        ·
      </span>
      <Button type="button" size="sm" variant="outline" onClick={onMove}>
        {W.moveTo}
      </Button>
      <Button type="button" size="sm" variant="outline" className="text-bad hover:text-bad" onClick={onDelete}>
        {W.deleteSet}
      </Button>
      <Button type="button" size="sm" variant="ghost" className="ml-auto text-muted-foreground" onClick={onClear}>
        {W.clear}
      </Button>
    </div>
  );
}
