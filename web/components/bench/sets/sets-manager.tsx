"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { RadioRow, SearchField } from "@/components/kit/console/fields";
import { ConfirmModal, ConsoleModal, ModalFrame } from "@/components/kit/console/modal";
import { BENCH } from "../dictionary";
import { SETS_KEY, setName, setsApi, type DraftSummary, type Folder, type RecordedMade, type SetSummary } from "./api";
import { listed, places as placesOf, setsOf, stillTicked, tickAll, ticked as tickedOf, toMove, folderKey, type Place, type PlaceKey } from "./manager-model";
import { PlaceList, placeName, type FolderEdit } from "./manager-places";
import { DraftRow, HeaderRow, SelectionBar, SetRow, type RowActions } from "./manager-rows";

/*
 * « Manage sets » (owner, round 7: « one clear manager, two panes like Add models »), the console's `lg` modal. Left,
 * the places: All sets, the drafts, each folder with its count, the sets in none, the lead's; « New folder » below.
 * Right, the place's sets as rows under a search: a tick, the name, its questions, its source, its date, and on hover
 * its actions in words. A row is dragged onto a folder to move it (with every ticked row when it is ticked); ticking
 * rows shows « N selected · Move to… · Delete… » under them; « Move to… » is the keyboard's way (a folder picked in a
 * small modal), « Delete… » asks first in the `sm` confirmation. The footer's primary opens the chosen row's set in
 * the workbench. The lead's sets: Open and Duplicate, said once above them.
 */

const W = BENCH.sets.manager;
const R = BENCH.sets.remove;
export const DRAFTS_KEY = [...SETS_KEY, "drafts"] as const;

type Callbacks = {
  /** A set opened in the workbench: the dialog closes. */
  onOpen: (id: string) => void;
  onEdit: (id: string) => void;
  onDraft: (id: string) => void;
  onDuplicated: (copy: SetSummary) => void;
  onRecorded: (made: RecordedMade) => void;
};

/** The manager's state: the place, the search, the chosen row, the ticks, the folder being named, the writes. */
export function useSetsManager({ sets, folders, setId, older }: { sets: SetSummary[]; folders: Folder[]; setId: string | null; older: boolean }, cb: Callbacks) {
  const queryClient = useQueryClient();
  const drafts = useQuery({ queryKey: DRAFTS_KEY, queryFn: setsApi.drafts }).data ?? [];
  const shown = listed(sets, { older, inUse: setId });
  const inUse = shown.find((s) => s.set === setId);
  const [place, setPlace] = useState<PlaceKey>(() => (inUse?.read_only ? "lead" : inUse?.folder ? folderKey(inUse.folder) : inUse ? "none" : "all"));
  const [search, setSearch] = useState("");
  const [chosen, setChosen] = useState<string | null>(setId);
  const [tickedRaw, setTicked] = useState<ReadonlySet<string>>(new Set());
  const ticked = stillTicked(tickedRaw, shown);
  const [renamingSet, setRenamingSet] = useState<string | null>(null);
  const [folderEdit, setFolderEdit] = useState<{ renaming: string | null; creating: boolean; error: string | null }>({ renaming: null, creating: false, error: null });
  const [moving, setMoving] = useState<string[] | null>(null);
  const [deleting, setDeleting] = useState<SetSummary[] | null>(null);
  const [notice, setNotice] = useState<{ text: string; bad: boolean } | null>(null);

  const places = placesOf(shown, folders, drafts.length);
  const current = places.find((p) => p.key === place) ?? places[0];
  const rows = setsOf(shown, folders, current.key, search);
  const refresh = () => queryClient.invalidateQueries({ queryKey: SETS_KEY });
  const fail = (e: Error) => setNotice({ text: e.message, bad: true });

  const move = useMutation({
    mutationFn: ({ ids, folder }: { ids: string[]; folder: string | null }) => setsApi.moveMany(ids, folder),
    onSuccess: async () => {
      await refresh();
      setMoving(null);
      setNotice(null);
    },
    onError: fail,
  });
  const remove = useMutation({
    mutationFn: (gone: SetSummary[]) => (gone.length === 1 ? setsApi.remove(gone[0].set) : setsApi.removeMany(gone.map((s) => s.set))),
    onSuccess: async () => {
      await refresh();
      setDeleting(null);
      setTicked(new Set());
    },
  });
  const rename = useMutation({
    mutationFn: ({ id, title }: { id: string; title: string }) => setsApi.rename(id, title),
    onSuccess: async () => {
      await refresh();
      setRenamingSet(null);
    },
  });
  const duplicate = useMutation({
    mutationFn: (s: SetSummary) => setsApi.duplicate(s.set),
    onSuccess: async (copy) => {
      await refresh();
      cb.onDuplicated(copy);
      setPlace(copy.folder ? folderKey(copy.folder) : "none");
      setChosen(copy.set);
      setSearch("");
    },
    onError: fail,
  });
  const record = useMutation({
    mutationFn: (s: SetSummary) => setsApi.recordSession(s.set),
    onSuccess: async (made) => {
      await queryClient.invalidateQueries({ queryKey: ["bench"] });
      setNotice({ text: W.recorded(made.session.name), bad: false });
      cb.onRecorded(made);
    },
    onError: fail,
  });
  const folderWrite = useMutation({
    mutationFn: (w: { kind: "create"; name: string } | { kind: "rename"; name: string; to: string } | { kind: "remove"; name: string }) =>
      w.kind === "create" ? setsApi.newFolder(w.name) : w.kind === "rename" ? setsApi.renameFolder(w.name, w.to) : setsApi.removeFolder(w.name).then(() => null),
    onSuccess: async (made, w) => {
      await refresh();
      setFolderEdit({ renaming: null, creating: false, error: null });
      if (w.kind === "remove" && place === folderKey(w.name)) setPlace("all");
      if (w.kind !== "remove" && made) setPlace(folderKey(made.name));
    },
    onError: (e, w) => (w.kind === "remove" ? fail(e) : setFolderEdit((f) => ({ ...f, error: e.message }))),
  });

  const moveIds = (ids: string[], folder: string | null) => {
    const really = toMove(ids, shown, folder);
    if (really.length > 0) move.mutate({ ids: really, folder });
  };
  const edit: FolderEdit = {
    ...folderEdit,
    pending: folderWrite.isPending,
    start: (name) => setFolderEdit({ renaming: name, creating: false, error: null }),
    startNew: () => setFolderEdit({ renaming: null, creating: true, error: null }),
    stop: () => setFolderEdit({ renaming: null, creating: false, error: null }),
    rename: (name, to) => folderWrite.mutate({ kind: "rename", name, to }),
    create: (name) => folderWrite.mutate({ kind: "create", name }),
    remove: (p: Place) => {
      if (p.kind !== "folder" || p.name === null) return;
      if (p.count > 0) setNotice({ text: W.notEmpty(p.name, p.count), bad: true });
      else folderWrite.mutate({ kind: "remove", name: p.name });
    },
  };
  const actions: RowActions = {
    open: (s) => cb.onOpen(s.set),
    edit: (s) => cb.onEdit(s.set),
    duplicate: (s) => duplicate.mutate(s),
    moveTo: (ids) => setMoving(ids),
    rename: (s, title) => rename.mutate({ id: s.set, title }),
    record: (s) => record.mutate(s),
    remove: (gone) => {
      remove.reset();
      setDeleting(gone);
    },
  };
  return {
    sets: shown,
    folders,
    drafts,
    places,
    place: current,
    choosePlace: (key: PlaceKey) => {
      setPlace(key);
      setNotice(null);
    },
    search,
    setSearch,
    rows,
    chosen: shown.find((s) => s.set === chosen) ?? null,
    choose: setChosen,
    setId,
    ticked,
    tick: (id: string) => setTicked((t) => tickedOf(t, id)),
    tickAll: () => setTicked((t) => tickAll(t, rows)),
    clearTicks: () => setTicked(new Set()),
    renamingSet,
    setRenamingSet: (id: string | null) => {
      rename.reset();
      setRenamingSet(id);
    },
    rename,
    edit,
    moveIds,
    move,
    moving,
    setMoving,
    deleting,
    setDeleting,
    remove,
    notice,
    actions,
    onDraft: cb.onDraft,
  };
}

export type ManagerState = ReturnType<typeof useSetsManager>;

/** « Open in workbench »: the chosen row's set loads in the workbench (the loaded set is chosen when it opens). A
 * row's double-click does the same for its own set (`actions.open`). */
export function openChosen(m: Pick<ManagerState, "chosen" | "actions">): void {
  if (m.chosen) m.actions.open(m.chosen);
}

/** The manager's frame: the places, the rows, the selection bar, « Open in workbench ». Exported for the render test. */
export function SetsManagerFrame({ state: m, onClose }: { state: ManagerState; onClose: () => void }) {
  const canAct = useCanAct();
  const mine = m.sets.filter((s) => !s.read_only).length;
  const writable = m.rows.filter((s) => !s.read_only);
  const allTicked = writable.length > 0 && writable.every((s) => m.ticked.has(s.set));
  const someTicked = writable.some((s) => m.ticked.has(s.set));
  const showsLead = m.rows.some((s) => s.read_only);
  const isDrafts = m.place.kind === "drafts";
  return (
    <>
    <ModalFrame
      title={W.title}
      lead={W.lead(mine, m.folders.length)}
      onClose={onClose}
      secondary={{ label: W.close }}
      note={<span className="text-muted-foreground">{W.dropHint}</span>}
      bodyClassName="flex overflow-hidden p-0"
      primary={{
        label: W.primary,
        blocked: m.chosen ? null : W.pickToOpen,
        onSubmit: () => openChosen(m),
      }}
    >
      <div className="grid min-h-0 flex-1 grid-rows-[auto_minmax(0,1fr)] border-t sm:grid-cols-[13rem_minmax(0,1fr)] sm:grid-rows-1">
        <PlaceList places={m.places} selected={m.place.key} canAct={canAct} edit={m.edit} onSelect={m.choosePlace} onDropIds={m.moveIds} />
        <section aria-label={placeName(m.place)} className="flex min-h-0 min-w-0 flex-col">
          <div className="flex items-center gap-3 border-b px-4 py-2.5">
            <h3 lang={m.place.kind === "folder" ? "fr" : undefined} className="min-w-0 truncate text-sm font-medium">
              {placeName(m.place)}
            </h3>
            <span className="shrink-0 text-xs text-muted-foreground tabular-nums">{m.search.trim() ? W.shown(m.rows.length, m.place.count) : m.place.count}</span>
            {m.move.isPending && <span className="text-xs text-muted-foreground">{W.moving}</span>}
            <SearchField value={m.search} onChange={m.setSearch} label={W.search} className="ml-auto w-56" />
          </div>
          {m.notice && (
            <p role={m.notice.bad ? "alert" : "status"} className={m.notice.bad ? "border-b px-4 py-2 text-xs text-bad" : "border-b px-4 py-2 text-xs text-muted-foreground"}>
              {m.notice.text}
            </p>
          )}
          {showsLead && !isDrafts && <p className="border-b bg-muted/30 px-4 py-2 text-xs text-muted-foreground">{W.leadNotice}</p>}
          {isDrafts ? (
            <ul role="rowgroup" className="scroll-thin min-h-0 flex-1 overflow-y-auto">
              {m.drafts.map((d: DraftSummary) => (
                <DraftRow key={d.id} d={d} onOpen={() => m.onDraft(d.id)} />
              ))}
            </ul>
          ) : (
            <div role="grid" aria-label={placeName(m.place)} className="flex min-h-0 flex-1 flex-col">
              <HeaderRow allTicked={allTicked} someTicked={someTicked} canTick={canAct && writable.length > 0} onTickAll={m.tickAll} />
              <ul role="rowgroup" className="scroll-thin min-h-0 flex-1 overflow-y-auto">
                {m.rows.length === 0 && (
                  <li className="px-4 py-6 text-center text-sm text-muted-foreground">{m.search.trim() ? W.noMatch : W.empty}</li>
                )}
                {m.rows.map((s) => (
                  <SetRow
                    key={s.set}
                    s={s}
                    inUse={s.set === m.setId}
                    chosen={s.set === m.chosen?.set}
                    ticked={m.ticked.has(s.set)}
                    allTicked={m.ticked}
                    canAct={canAct}
                    renaming={m.renamingSet === s.set}
                    renamePending={m.rename.isPending}
                    renameError={m.renamingSet === s.set ? (m.rename.error?.message ?? null) : null}
                    actions={m.actions}
                    onChoose={() => m.choose(s.set)}
                    onTick={() => m.tick(s.set)}
                    onRenaming={(on) => m.setRenamingSet(on ? s.set : null)}
                  />
                ))}
              </ul>
              <SelectionBar
                count={m.ticked.size}
                onMove={() => m.setMoving([...m.ticked])}
                onDelete={() => m.actions.remove(m.sets.filter((s) => m.ticked.has(s.set)))}
                onClear={m.clearTicks}
              />
            </div>
          )}
        </section>
      </div>
    </ModalFrame>
      {/* Beside the frame, not in its form: a nested modal's submit must not reach « Open in workbench ». */}
      <MovePicker
        key={m.moving?.join() ?? "closed"}
        ids={m.moving}
        folders={m.folders}
        pending={m.move.isPending}
        error={m.move.error}
        onCancel={() => m.setMoving(null)}
        onMove={(folder) => m.moving && m.moveIds(m.moving, folder)}
      />
      <DeleteSets
        sets={m.deleting}
        pending={m.remove.isPending}
        error={m.remove.error}
        onCancel={() => m.setDeleting(null)}
        onConfirm={() => m.deleting && m.remove.mutate(m.deleting)}
      />
    </>
  );
}

/** « Move to… »: the folders as radio rows (and « Not in a folder »), then « Move N sets ». */
function MovePicker({
  ids,
  folders,
  pending,
  error,
  onCancel,
  onMove,
}: {
  ids: string[] | null;
  folders: Folder[];
  pending: boolean;
  error: Error | null;
  onCancel: () => void;
  onMove: (folder: string | null) => void;
}) {
  const [to, setTo] = useState<string | null | undefined>(undefined);
  const n = ids?.length ?? 0;
  return (
    <ConsoleModal
      open={ids !== null}
      onOpenChange={(o) => {
        if (!o) {
          setTo(undefined);
          onCancel();
        }
      }}
      size="sm"
      title={W.moveTitle(n)}
      lead={W.moveLead}
      error={error}
      primary={{
        label: W.moveAction(n),
        pendingLabel: W.moving,
        pending,
        blocked: to === undefined ? W.movePick : null,
        onSubmit: () => to !== undefined && onMove(to),
      }}
    >
      <div role="radiogroup" aria-label={W.moveTitle(n)} className="space-y-0.5">
        <RadioRow selected={to === null} onSelect={() => setTo(null)}>
          {BENCH.sets.folders.none}
        </RadioRow>
        {folders.map((f) => (
          <RadioRow key={f.name} selected={to === f.name} onSelect={() => setTo(f.name)}>
            <span lang="fr">{f.name}</span>
          </RadioRow>
        ))}
      </div>
    </ConsoleModal>
  );
}


/** What the confirmation says: « Delete set X? » and its questions, or « Delete 3 sets? » and theirs in all. */
export function deleteWords(sets: readonly SetSummary[]): { title: string; body: string; action: string } {
  const questions = sets.reduce((sum, s) => sum + s.questions, 0);
  return sets.length === 1
    ? { title: R.title(setName(sets[0])), body: R.lead(questions), action: R.confirm }
    : { title: R.titleMany(sets.length), body: R.leadMany(questions), action: R.confirmMany(sets.length) };
}

/** « Delete set X? N questions. » (or « Delete 3 sets? »), the `sm` confirmation; the API's refusal in its footer. */
export function DeleteSets({
  sets,
  pending,
  error,
  onCancel,
  onConfirm,
}: {
  sets: SetSummary[] | null;
  pending: boolean;
  error: Error | null;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const words = deleteWords(sets ?? []);
  return (
    <ConfirmModal
      open={sets !== null}
      onOpenChange={(o) => !o && onCancel()}
      {...words}
      pendingLabel={R.deleting}
      pending={pending}
      error={error}
      onConfirm={onConfirm}
    />
  );
}
