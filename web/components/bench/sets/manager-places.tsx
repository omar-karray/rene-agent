"use client";

import { Plus } from "lucide-react";
import { useState, type DragEvent } from "react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { FOLDER_CHARS } from "./folders";
import { InlineName } from "./inline-name";
import { DRAG_TYPE, dropFolder, type Place, type PlaceKey } from "./manager-model";

/*
 * The manager's left pane (round 7): All sets, the drafts, each folder with its count, the sets in no folder, the
 * lead's (read-only, their own group, below a rule). A folder is renamed in place (a double-click, or « Rename » in its
 * « ⋯ » menu), deleted from that menu (when it holds sets, the reason shows instead), and a set dragged from the right
 * pane drops onto a folder or onto « Not in a folder ». « New folder » sits at the bottom.
 */

const W = BENCH.sets.manager;
const F = BENCH.sets.folders;

export const placeName = (p: Place) =>
  p.kind === "folder" ? (p.name as string) : p.kind === "all" ? W.all : p.kind === "drafts" ? W.drafts : p.kind === "lead" ? F.lead : F.none;

/** A drop on a place: the dragged ids read from the event, handed to `move` with the place's folder. Exported for the
 * render test (no DOM drag there). */
export function dropHandler(place: Place, move: (ids: string[], folder: string | null) => void) {
  return (e: Pick<DragEvent, "preventDefault" | "dataTransfer">) => {
    const folder = dropFolder(place);
    const raw = e.dataTransfer.getData(DRAG_TYPE);
    if (folder === undefined || !raw) return;
    e.preventDefault();
    const ids = JSON.parse(raw) as unknown;
    if (Array.isArray(ids) && ids.every((id) => typeof id === "string") && ids.length > 0) move(ids, folder);
  };
}

export type FolderEdit = {
  /** The folder being renamed, and the API's refusal of the last try. */
  renaming: string | null;
  creating: boolean;
  pending: boolean;
  error: string | null;
  start: (name: string) => void;
  startNew: () => void;
  stop: () => void;
  rename: (name: string, to: string) => void;
  create: (name: string) => void;
  remove: (place: Place) => void;
};

function PlaceRow({
  place,
  selected,
  over,
  canAct,
  edit,
  onSelect,
  onOver,
  onDropIds,
}: {
  place: Place;
  selected: boolean;
  over: boolean;
  canAct: boolean;
  edit: FolderEdit;
  onSelect: () => void;
  onOver: (on: boolean) => void;
  onDropIds: (ids: string[], folder: string | null) => void;
}) {
  const name = placeName(place);
  const folder = place.kind === "folder";
  const renaming = folder && edit.renaming === place.name;
  const target = place.droppable && canAct;
  const onDragOver = (e: DragEvent) => {
    if (!target || !e.dataTransfer.types.includes(DRAG_TYPE)) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "move";
    onOver(true);
  };
  const drop = dropHandler(place, onDropIds);
  return (
    <li
      data-place={place.key}
      data-drop-over={over || undefined}
      onDragOver={onDragOver}
      onDragLeave={() => onOver(false)}
      onDrop={(e) => {
        onOver(false);
        if (target) drop(e);
      }}
      className={cn(
        "group/place relative flex items-center rounded-md transition-colors",
        selected ? "bg-muted" : "hover:bg-muted/60",
        over && "bg-gen/10 ring-2 ring-gen/40",
      )}
    >
      {renaming ? (
        <div className="w-full px-2 py-1.5">
          <InlineName
            value={place.name as string}
            label={W.renameLabel(name)}
            maxLength={FOLDER_CHARS}
            pending={edit.pending}
            error={edit.error}
            hint={W.renameHint}
            onSave={(to) => edit.rename(place.name as string, to)}
            onCancel={edit.stop}
          />
        </div>
      ) : (
        <>
          <button
            type="button"
            aria-current={selected || undefined}
            onClick={onSelect}
            onDoubleClick={() => folder && canAct && edit.start(place.name as string)}
            className="flex min-w-0 flex-1 items-center gap-2 rounded-md px-2.5 py-1.5 text-left text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring/25"
          >
            <span lang={folder ? "fr" : undefined} className={cn("min-w-0 flex-1 truncate", selected && "font-medium")}>
              {name}
            </span>
            <span className="shrink-0 text-xs text-muted-foreground tabular-nums">{place.count}</span>
          </button>
          {folder && canAct && (
            <DropdownMenu modal={false}>
              <DropdownMenuTrigger asChild>
                <Button
                  type="button"
                  size="icon-xs"
                  variant="ghost"
                  aria-label={W.folderActions(name)}
                  className="mr-1 text-muted-foreground opacity-0 group-hover/place:opacity-100 focus-visible:opacity-100 data-[state=open]:opacity-100"
                >
                  ⋯
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="min-w-36">
                <DropdownMenuItem onSelect={() => edit.start(place.name as string)}>{W.rename}</DropdownMenuItem>
                <DropdownMenuItem className="text-bad focus:text-bad" onSelect={() => edit.remove(place)}>
                  {W.remove}
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          )}
        </>
      )}
    </li>
  );
}

export function PlaceList({
  places,
  selected,
  canAct,
  edit,
  onSelect,
  onDropIds,
}: {
  places: readonly Place[];
  selected: PlaceKey;
  canAct: boolean;
  edit: FolderEdit;
  onSelect: (key: PlaceKey) => void;
  onDropIds: (ids: string[], folder: string | null) => void;
}) {
  const [over, setOver] = useState<PlaceKey | null>(null);
  const row = (p: Place) => (
    <PlaceRow
      key={p.key}
      place={p}
      selected={p.key === selected}
      over={over === p.key}
      canAct={canAct}
      edit={edit}
      onSelect={() => onSelect(p.key)}
      onOver={(on) => setOver(on ? p.key : (o) => (o === p.key ? null : o))}
      onDropIds={onDropIds}
    />
  );
  const mine = places.filter((p) => p.kind !== "lead");
  const lead = places.filter((p) => p.kind === "lead");
  return (
    <nav aria-label={W.places} className="scroll-thin flex min-h-0 flex-col overflow-y-auto border-b p-2 sm:border-r sm:border-b-0">
      <p className="px-2.5 pt-1 pb-2 text-[11px] font-medium text-muted-foreground">{W.places}</p>
      <ul className="space-y-0.5">{mine.map(row)}</ul>
      {lead.length > 0 && <ul className="mt-2 space-y-0.5 border-t pt-2">{lead.map(row)}</ul>}
      <div className="mt-2 border-t pt-2">
        {edit.creating ? (
          <div className="px-2 py-1">
            <InlineName
              value=""
              label={F.name}
              maxLength={FOLDER_CHARS}
              pending={edit.pending}
              error={edit.error}
              hint={F.rules}
              onSave={edit.create}
              onCancel={edit.stop}
            />
          </div>
        ) : (
          canAct && (
            <Button type="button" size="sm" variant="ghost" className="w-full justify-start text-muted-foreground" onClick={edit.startNew}>
              <Plus aria-hidden /> {F.newFolder}
            </Button>
          )
        )}
      </div>
    </nav>
  );
}
