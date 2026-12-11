"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  ChevronRight,
  Copy,
  Eye,
  FilePen,
  Folder as FolderIcon,
  FolderInput,
  FolderPlus,
  LoaderCircle,
  Lock,
  Mic,
  Pencil,
  Trash2,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useCanAct } from "@/app/console/_components/can-act";
import { actionTitle } from "@/lib/account";
import { ofSet } from "@/lib/bench-activity";
import { cn } from "@/lib/utils";
import { ActivityDot, useBenchActivity } from "../activity";
import { BENCH } from "../dictionary";
import { ActionHint } from "../action-hint";
import { SETS_KEY, setName, setsApi, type DraftSummary, type Folder, type RecordedMade, type SetSummary } from "./api";
import { FolderForm, FolderSelect } from "./folders";
import { setGroups, type SetGroup } from "./groups";
import { SetMarks } from "./set-marks";
import { useDuplicate } from "./set-menu";

/*
 * The sets panel's list (owner, round 6: « Manage sets » opens a wide side panel, not a modal): the folder tree (the
 * PO's folders, even empty; the sets in none; the lead's, read-only), each folding. A folder is created, renamed in
 * place, or deleted once empty. A set opens in the workbench, is edited (the panel's edit view), duplicated, moved to
 * another folder (a folder picker in its row), or deleted after a small confirmation (« Delete set X? N questions. »);
 * a set from a conversation may also keep its answers as a recorded session, asked here, never made by itself. The
 * lead's sets: View and Duplicate only. The drafts not saved yet (a generation left running, a paste) come first.
 */

export const DRAFTS_KEY = [...SETS_KEY, "drafts"] as const;

const W = BENCH.sets.manage;
const F = BENCH.sets.folders;
const ICON = "text-muted-foreground hover:text-foreground";

/** The confirmation's content (exported for its render check: a dialog renders nothing on the server). */
export function DeleteSetBody({ s, onDone }: { s: SetSummary; onDone: (deleted: boolean) => void }) {
  const R = BENCH.sets.remove;
  const queryClient = useQueryClient();
  const remove = useMutation({
    mutationFn: () => setsApi.remove(s.set),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: SETS_KEY });
      onDone(true);
    },
  });
  return (
    <>
      <DialogHeader>
        <DialogTitle lang="fr">{R.title(setName(s))}</DialogTitle>
        <DialogDescription>{R.lead(s.questions)}</DialogDescription>
      </DialogHeader>
      {remove.error && (
        <p role="alert" className="text-xs text-bad">
          {R.refused(remove.error.message)}
        </p>
      )}
      <DialogFooter>
        <Button variant="outline" onClick={() => onDone(false)}>
          {BENCH.sets.cancel}
        </Button>
        <Button variant="destructive" disabled={remove.isPending} onClick={() => remove.mutate()}>
          {remove.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Trash2 aria-hidden />}
          {remove.isPending ? R.deleting : R.confirm}
        </Button>
      </DialogFooter>
    </>
  );
}

function IconAction({ hint, label, onClick, disabled, children }: { hint: string | undefined; label: string; onClick: () => void; disabled?: boolean; children: ReactNode }) {
  return (
    <ActionHint hint={hint} wrap>
      <Button type="button" size="icon-xs" variant="ghost" aria-label={label} disabled={disabled} onClick={onClick} className={ICON}>
        {children}
      </Button>
    </ActionHint>
  );
}

function ManagedSet({
  s,
  inUse,
  folders,
  onOpen,
  onEdit,
  onDuplicated,
  onDelete,
  onRecorded,
}: {
  s: SetSummary;
  inUse: boolean;
  folders: Folder[];
  onOpen: () => void;
  onEdit: () => void;
  onDuplicated: (copy: SetSummary) => void;
  onDelete: () => void;
  onRecorded: (made: RecordedMade) => void;
}) {
  const canAct = useCanAct();
  const queryClient = useQueryClient();
  const activity = ofSet(useBenchActivity().data ?? [], s.set);
  const name = setName(s);
  const [moving, setMoving] = useState(false);
  const duplicate = useDuplicate(s.set, onDuplicated);
  const move = useMutation({
    mutationFn: (folder: string | null) => setsApi.move(s.set, folder),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: SETS_KEY });
      setMoving(false);
    },
  });
  const record = useMutation({
    mutationFn: () => setsApi.recordSession(s.set),
    onSuccess: async (made) => {
      await queryClient.invalidateQueries({ queryKey: ["bench"] });
      onRecorded(made);
    },
  });
  const lead = Boolean(s.read_only);
  const error = duplicate.error ?? move.error ?? record.error;
  return (
    <li className={cn("rounded-md px-2 py-1 text-xs", inUse ? "bg-muted" : "hover:bg-muted/50")}>
      <div className="flex min-h-7 items-center gap-2">
        <span className="flex w-2 shrink-0 justify-center">
          <ActivityDot activity={activity} />
        </span>
        {lead && <Lock className="size-3 shrink-0 text-muted-foreground" aria-label={W.leadOnly} role="img" />}
        <span lang="fr" className={cn("min-w-0 truncate", inUse && "font-medium")}>
          {name}
        </span>
        <SetMarks s={s} />
        <span className="ml-auto shrink-0 text-muted-foreground tabular-nums">{BENCH.sets.card.questions(s.questions)}</span>
        <span className="w-12 shrink-0 text-right text-muted-foreground tabular-nums">{BENCH.sets.card.day(s.created_at)}</span>
        <span className="flex shrink-0 items-center">
          {lead ? (
            <IconAction hint={W.view(name)} label={W.view(name)} onClick={onEdit}>
              <Eye aria-hidden />
            </IconAction>
          ) : (
            <IconAction hint={W.edit(name)} label={W.edit(name)} onClick={onEdit}>
              <Pencil aria-hidden />
            </IconAction>
          )}
          <IconAction hint={actionTitle(canAct, W.duplicate(name))} label={W.duplicate(name)} disabled={!canAct || duplicate.isPending} onClick={() => duplicate.mutate()}>
            {duplicate.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Copy aria-hidden />}
          </IconAction>
          {!lead && (
            <IconAction hint={actionTitle(canAct, W.move(name))} label={W.move(name)} disabled={!canAct} onClick={() => setMoving(!moving)}>
              <FolderInput aria-hidden />
            </IconAction>
          )}
          {!lead && s.thread && (
            <IconAction hint={actionTitle(canAct, W.record(name))} label={W.record(name)} disabled={!canAct || record.isPending || record.isSuccess} onClick={() => record.mutate()}>
              {record.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Mic aria-hidden />}
            </IconAction>
          )}
          {!lead && (
            <IconAction hint={actionTitle(canAct, W.remove(name))} label={W.remove(name)} disabled={!canAct} onClick={onDelete}>
              <Trash2 aria-hidden />
            </IconAction>
          )}
          <IconAction hint={W.open(name)} label={W.open(name)} onClick={onOpen}>
            <ArrowRight aria-hidden />
          </IconAction>
        </span>
      </div>
      {moving && (
        <div className="flex items-center gap-2 py-1 pl-4">
          <FolderSelect folders={folders} value={s.folder ?? null} label={W.moveTo(name)} disabled={move.isPending} onChange={(f) => move.mutate(f)} />
          {move.isPending && <LoaderCircle className="size-3.5 animate-spin text-muted-foreground" aria-hidden />}
        </div>
      )}
      {record.data && <p className="pl-4 text-[11px] text-muted-foreground">{W.recorded(record.data.session.name)}</p>}
      {error && <p className="pl-4 text-[11px] text-bad">{error.message}</p>}
    </li>
  );
}

/** The drafts held, not saved yet: each opens its draft view. Exported for its render check. */
export function DraftList({ drafts, onDraft }: { drafts: DraftSummary[]; onDraft: (id: string) => void }) {
  if (drafts.length === 0) return null;
  return (
    <div>
      <p className="flex h-7 items-center gap-1.5 px-1 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">
        <FilePen aria-hidden className="size-3" /> {W.drafts} <span className="tabular-nums">{drafts.length}</span>
      </p>
      <ul className="space-y-px pl-3">
        {drafts.map((d) => (
          <li key={d.id}>
            <button
              type="button"
              onClick={() => onDraft(d.id)}
              aria-label={W.openDraft(d.title ?? d.id)}
              className="flex min-h-7 w-full items-center gap-2 rounded-md px-2 text-left text-xs hover:bg-muted/50"
            >
              <span lang="fr" className="min-w-0 truncate">{d.title ?? d.id}</span>
              <span className="rounded border px-1 py-px font-mono text-[10px] text-muted-foreground">{BENCH.sets.edit.origin[d.origin] ?? d.origin}</span>
              <span className="ml-auto text-muted-foreground tabular-nums">{BENCH.sets.card.questions(d.questions)}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function FolderHead({ group, open, onToggle }: { group: SetGroup; open: boolean; onToggle: () => void }) {
  const canAct = useCanAct();
  const queryClient = useQueryClient();
  const [renaming, setRenaming] = useState(false);
  const name = group.kind === "folder" ? (group.name as string) : group.kind === "lead" ? F.lead : F.none;
  const remove = useMutation({
    mutationFn: () => setsApi.removeFolder(name),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: SETS_KEY }),
  });
  const held = group.folder?.sets ?? group.sets.length;
  if (renaming) return <div className="py-1 pl-5"><FolderForm renaming={name} onDone={() => setRenaming(false)} /></div>;
  return (
    <div className="flex h-7 items-center gap-1 text-[11px] text-muted-foreground">
      <ActionHint hint={group.kind === "lead" ? F.leadHint : undefined}>
        <button
          type="button"
          aria-expanded={open}
          aria-label={open ? F.fold(name) : F.unfold(name)}
          onClick={onToggle}
          className="flex min-w-0 flex-1 items-center gap-1.5 rounded px-1 py-0.5 text-left outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
        >
          <ChevronRight aria-hidden className={cn("size-3 shrink-0 transition-transform motion-reduce:transition-none", open && "rotate-90")} />
          {group.kind === "lead" ? <Lock aria-hidden className="size-3 shrink-0" /> : <FolderIcon aria-hidden className="size-3 shrink-0" />}
          <span lang="fr" className="truncate font-medium tracking-wide uppercase">{name}</span>
          <span className="tabular-nums">{group.sets.length}</span>
        </button>
      </ActionHint>
      {group.kind === "folder" && (
        <>
          <IconAction hint={actionTitle(canAct, F.rename(name))} label={F.rename(name)} disabled={!canAct} onClick={() => setRenaming(true)}>
            <Pencil aria-hidden />
          </IconAction>
          <IconAction
            hint={actionTitle(canAct, held > 0 ? F.notEmpty(held) : F.removeHint)}
            label={F.remove(name)}
            disabled={!canAct || held > 0 || remove.isPending}
            onClick={() => remove.mutate()}
          >
            <Trash2 aria-hidden />
          </IconAction>
        </>
      )}
      {remove.error && <span className="text-bad">{remove.error.message}</span>}
    </div>
  );
}

export function SetsManager({
  sets,
  folders,
  setId,
  older,
  onOpen,
  onEdit,
  onDraft,
  onDuplicated,
  onRecorded,
}: {
  sets: SetSummary[];
  folders: Folder[];
  /** The set in the workbench. */
  setId: string | null;
  /** The lead's older versions shown (« Set ▾ »). */
  older: boolean;
  onOpen: (id: string) => void;
  onEdit: (id: string) => void;
  onDraft: (id: string) => void;
  onDuplicated: (copy: SetSummary) => void;
  /** A conversation set's recorded session was made: the page may open it. */
  onRecorded: (made: RecordedMade) => void;
}) {
  const canAct = useCanAct();
  const [creating, setCreating] = useState(false);
  const [folded, setFolded] = useState<ReadonlySet<string>>(new Set());
  const [deleting, setDeleting] = useState<SetSummary | null>(null);
  const groups = setGroups(sets, folders, { older, inUse: setId });
  const drafts = useQuery({ queryKey: DRAFTS_KEY, queryFn: setsApi.drafts }).data ?? [];
  const toggle = (key: string) =>
    setFolded((all) => {
      const next = new Set(all);
      if (!next.delete(key)) next.add(key);
      return next;
    });
  return (
    <div className="space-y-3">
      {creating ? (
        <FolderForm renaming={null} onDone={() => setCreating(false)} />
      ) : (
        <ActionHint hint={actionTitle(canAct)} wrap>
          <Button size="sm" variant="outline" disabled={!canAct} onClick={() => setCreating(true)}>
            <FolderPlus aria-hidden /> {F.newFolder}
          </Button>
        </ActionHint>
      )}
      <div role="group" aria-label={W.list} className="space-y-2">
        <DraftList drafts={drafts} onDraft={onDraft} />
        {groups.map((g) => {
          const open = !folded.has(g.key);
          return (
            <div key={g.key}>
              <FolderHead group={g} open={open} onToggle={() => toggle(g.key)} />
              {open && (
                <ul className="space-y-px pl-3">
                  {g.sets.map((s) => (
                    <ManagedSet
                      key={s.set}
                      s={s}
                      inUse={s.set === setId}
                      folders={folders}
                      onOpen={() => onOpen(s.set)}
                      onEdit={() => onEdit(s.set)}
                      onDuplicated={onDuplicated}
                      onDelete={() => setDeleting(s)}
                      onRecorded={onRecorded}
                    />
                  ))}
                </ul>
              )}
            </div>
          );
        })}
      </div>
      <Dialog open={deleting !== null} onOpenChange={(o) => !o && setDeleting(null)}>
        <DialogContent closeLabel={BENCH.sets.close} className="sm:max-w-md">
          {deleting && <DeleteSetBody key={deleting.set} s={deleting} onDone={() => setDeleting(null)} />}
        </DialogContent>
      </Dialog>
    </div>
  );
}
