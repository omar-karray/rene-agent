"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ChevronDown,
  ChevronRight,
  Eye,
  FileUp,
  Folder as FolderIcon,
  FolderPlus,
  Lock,
  MessagesSquare,
  MoreHorizontal,
  Pencil,
  Plus,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { GeneratorMark } from "@/components/generated";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useCanAct } from "@/app/console/_components/can-act";
import { actionTitle } from "@/lib/account";
import { ofSet } from "@/lib/bench-activity";
import { cn } from "@/lib/utils";
import { ActivityDot, useBenchActivity } from "../activity";
import { BENCH } from "../dictionary";
import { SETS_KEY, setName, setsApi, type Imported, type SetSummary, type ThreadSetMade } from "./api";
import { FolderDialog, useFolders } from "./folders";
import { setGroups, type SetGroup } from "./groups";
import { ImportDialog } from "./import-dialog";
import { SetEditDialog, type LayerOption } from "./set-edit-dialog";
import { SetMenu, type SetMenuAction } from "./set-menu";
import { ThreadDialog } from "./thread-dialog";
import { ActionHint } from "../action-hint";

/*
 * The question sets as the workbench's first card (owner, round 4 of 2026-12-11: « the card lists the sets; every
 * action opens a modal »). The sets grouped by folder (`groups.ts`: the PO's folders, the sets in none, the lead's
 * read-only sets), each group folding; a row is a set: its activity dot (sessions running on it, TC.34 part 4), its
 * name and marks, its questions, its date, and « Edit set » (a modal, `set-edit-dialog.tsx`; the lead's open
 * read-only, with « Duplicate to edit »). A click on a row opens the set in the workbench below. On top, « Set ▾ » for
 * the set in use (copy its id, Duplicate, the target's own actions such as René's « Resolve on today's state », older
 * versions) and « New set ▾ »: Generate (the page's generator modal, the target's inputs in it), Import, From a
 * conversation, New folder. A folder's « ⋯ » renames it, or deletes it once empty.
 */

const W = BENCH.sets.card;
const F = BENCH.sets.folders;
const CHIP = "rounded border px-1 py-px font-mono text-[10px] leading-none text-muted-foreground";

function Marks({ s }: { s: SetSummary }) {
  return (
    <>
      {s.source && <span className={CHIP}>{W.version(s.source, s.version)}</span>}
      {s.superseded && <span className={CHIP}>{W.superseded}</span>}
      {s.imported && (
        <ActionHint hint={W.importedHint(s.imported_from ?? null)}>
          <span className={CHIP}>
            {W.imported}
          </span>
        </ActionHint>
      )}
      {s.thread && (
        <ActionHint hint={W.conversationHint(s.thread)}>
          <span className={CHIP}>
            {W.conversation}
          </span>
        </ActionHint>
      )}
      {s.copy_of && (
        <ActionHint hint={W.copyHint(s.copy_of)}>
          <span className={CHIP}>
            {W.copy}
          </span>
        </ActionHint>
      )}
    </>
  );
}

function SetRow({ s, inUse, onPick, onEdit }: { s: SetSummary; inUse: boolean; onPick: () => void; onEdit: () => void }) {
  const activity = ofSet(useBenchActivity().data ?? [], s.set);
  const name = setName(s);
  return (
    <li
      className={cn(
        "group flex min-h-8 items-center gap-2 rounded-md pr-1 pl-2 text-xs transition-colors",
        inUse ? "bg-muted ring-1 ring-gen/30" : "hover:bg-muted/60",
      )}
    >
      <ActionHint hint={inUse ? W.inUse : W.pick(name)}>
        <button
          type="button"
          aria-current={inUse || undefined}
          aria-label={W.pick(name)}
          onClick={onPick}
          className="flex min-w-0 flex-1 items-center gap-2 py-1 text-left outline-none focus-visible:ring-2 focus-visible:ring-ring/50"
        >
          <span className="flex w-2 shrink-0 justify-center">
            <ActivityDot activity={activity} />
          </span>
          {s.read_only && <Lock className="size-3 shrink-0 text-muted-foreground" aria-label={W.locked} role="img" />}
          <span lang="fr" className={cn("min-w-0 truncate", inUse && "font-medium")}>
            {name}
          </span>
          <Marks s={s} />
          <ActionHint hint={W.questionsHint(s.questions)}>
            <span className="ml-auto shrink-0 text-muted-foreground tabular-nums">
              {W.questions(s.questions)}
            </span>
          </ActionHint>
          <span className="w-12 shrink-0 text-right text-muted-foreground tabular-nums">{W.day(s.created_at)}</span>
        </button>
      </ActionHint>
      <ActionHint hint={s.read_only ? W.view(name) : W.edit(name)}>
        <Button
          type="button"
          size="icon-xs"
          variant="ghost"
          aria-label={s.read_only ? W.view(name) : W.edit(name)}
          onClick={onEdit}
          className="text-muted-foreground hover:text-foreground"
        >
          {s.read_only ? <Eye aria-hidden /> : <Pencil aria-hidden />}
        </Button>
      </ActionHint>
    </li>
  );
}

function GroupHead({
  group,
  open,
  onToggle,
  onRename,
}: {
  group: SetGroup;
  open: boolean;
  onToggle: () => void;
  onRename: (name: string) => void;
}) {
  const canAct = useCanAct();
  const queryClient = useQueryClient();
  const name = group.kind === "folder" ? (group.name as string) : group.kind === "lead" ? F.lead : F.none;
  const remove = useMutation({
    mutationFn: () => setsApi.removeFolder(name),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: SETS_KEY }),
  });
  const held = group.folder?.sets ?? group.sets.length;
  return (
    <div className="flex h-7 items-center gap-1 pr-1 text-[11px] text-muted-foreground">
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
          <span className="truncate font-medium tracking-wide uppercase">{name}</span>
          <span className="tabular-nums">{group.sets.length}</span>
        </button>
      </ActionHint>
      {group.kind === "folder" && (
        <DropdownMenu modal={false}>
          <DropdownMenuTrigger asChild>
            <Button size="icon-xs" variant="ghost" aria-label={F.menu(name)} className="text-muted-foreground">
              <MoreHorizontal aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <ActionHint hint={actionTitle(canAct)} wrap>
              <DropdownMenuItem disabled={!canAct} onSelect={() => onRename(name)}>
                <Pencil aria-hidden /> {F.rename}
              </DropdownMenuItem>
            </ActionHint>
            <ActionHint hint={actionTitle(canAct, held > 0 ? F.notEmpty(held) : F.removeHint)} wrap>
              <DropdownMenuItem
                disabled={!canAct || held > 0 || remove.isPending}
                onSelect={() => remove.mutate()}
              >
                <Trash2 aria-hidden /> {F.remove}
              </DropdownMenuItem>
            </ActionHint>
          </DropdownMenuContent>
        </DropdownMenu>
      )}
      {remove.error && <span className="text-bad">{remove.error.message}</span>}
    </div>
  );
}

export function SetsCard({
  sets,
  setId,
  onPick,
  onGenerate,
  onImported,
  onThreadSet,
  onDuplicated,
  menuActions,
  layers,
  details,
}: {
  sets: SetSummary[];
  setId: string | null;
  onPick: (id: string) => void;
  /** « New set ▾ → Generate set »: the page's generator modal (the target's inputs in it). */
  onGenerate: () => void;
  /** « Import set » wrote a new set: the page opens it. */
  onImported: (imported: Imported) => void;
  /** « From a conversation » wrote a new set and its recorded session: the page opens them. */
  onThreadSet: (made: ThreadSetMade) => void;
  /** « Duplicate » wrote a copy: the page opens it. */
  onDuplicated: (copy: SetSummary) => void;
  /** The system under test's own actions in « Set ▾ » (René: « Resolve on today's state »). */
  menuActions?: SetMenuAction[];
  /** The layers a question may take, as the system under test names them (Edit set). */
  layers?: LayerOption[];
  /** How a set was made, as the system under test says it (Edit set, folded at its foot). */
  details?: (setId: string) => ReactNode;
}) {
  const canAct = useCanAct();
  const folders = useFolders().data ?? [];
  const [modal, setModal] = useState<"import" | "thread" | "folder" | null>(null);
  const [renaming, setRenaming] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [older, setOlder] = useState(false);
  const [folded, setFolded] = useState<ReadonlySet<string>>(new Set());
  const inUse = setId !== null ? sets.find((s) => s.set === setId) : undefined;
  const groups = setGroups(sets, folders, { older, inUse: setId });
  const toggle = (key: string) =>
    setFolded((all) => {
      const next = new Set(all);
      if (!next.delete(key)) next.add(key);
      return next;
    });
  return (
    <section aria-label={BENCH.sets.label} className="rounded-xl border bg-background">
      <header className="flex flex-wrap items-center gap-2 border-b px-3 py-2">
        <GeneratorMark />
        <h2 className="text-sm font-medium">{W.title}</h2>
        <span className="text-xs text-muted-foreground tabular-nums">{W.count(sets.length)}</span>
        {setId !== null && inUse && (
          <SetMenu
            setId={setId}
            title={inUse.title}
            onDuplicated={onDuplicated}
            actions={menuActions}
            superseded={sets.filter((s) => s.superseded).length}
            older={older}
            onOlder={setOlder}
          />
        )}
        <span className="ml-auto" />
        {/* Not modal: a dialog opens as the menu closes, and a modal menu would still hold the focus. */}
        <DropdownMenu modal={false}>
          <DropdownMenuTrigger asChild>
            <Button size="sm" variant="outline">
              <Plus aria-hidden /> {W.newSet} <ChevronDown aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <ActionHint hint={actionTitle(canAct)} wrap>
              <DropdownMenuItem disabled={!canAct} onSelect={onGenerate}>
                <Sparkles className="text-gen" aria-hidden /> {W.generate}
              </DropdownMenuItem>
            </ActionHint>
            <ActionHint hint={actionTitle(canAct)} wrap>
              <DropdownMenuItem disabled={!canAct} onSelect={() => setModal("import")}>
                <FileUp aria-hidden /> {W.importSet}
              </DropdownMenuItem>
            </ActionHint>
            <ActionHint hint={actionTitle(canAct)} wrap>
              <DropdownMenuItem disabled={!canAct} onSelect={() => setModal("thread")}>
                <MessagesSquare aria-hidden /> {W.fromThread}
              </DropdownMenuItem>
            </ActionHint>
            <DropdownMenuSeparator />
            <ActionHint hint={actionTitle(canAct)} wrap>
              <DropdownMenuItem
                disabled={!canAct}
                onSelect={() => {
                  setRenaming(null);
                  setModal("folder");
                }}
              >
                <FolderPlus aria-hidden /> {W.newFolder}
              </DropdownMenuItem>
            </ActionHint>
          </DropdownMenuContent>
        </DropdownMenu>
      </header>

      {sets.length === 0 && folders.length === 0 ? (
        <p className="px-4 py-3 text-sm text-muted-foreground">{W.empty}</p>
      ) : (
        <div aria-label={W.list} role="group" className="scroll-thin max-h-72 space-y-1 overflow-y-auto p-2">
          {groups.map((g) => {
            const open = !folded.has(g.key);
            return (
              <div key={g.key}>
                <GroupHead
                  group={g}
                  open={open}
                  onToggle={() => toggle(g.key)}
                  onRename={(name) => {
                    setRenaming(name);
                    setModal("folder");
                  }}
                />
                {open && (
                  <ul className="space-y-px pl-3">
                    {g.sets.map((s) => (
                      <SetRow key={s.set} s={s} inUse={s.set === setId} onPick={() => onPick(s.set)} onEdit={() => setEditing(s.set)} />
                    ))}
                  </ul>
                )}
              </div>
            );
          })}
        </div>
      )}

      <ImportDialog
        open={modal === "import"}
        onOpenChange={(o) => setModal(o ? "import" : null)}
        folders={folders}
        onImported={(imported) => {
          setModal(null);
          onImported(imported);
        }}
      />
      <ThreadDialog
        open={modal === "thread"}
        onOpenChange={(o) => setModal(o ? "thread" : null)}
        folders={folders}
        onMade={(made) => {
          setModal(null);
          onThreadSet(made);
        }}
      />
      {modal === "folder" && <FolderDialog key={renaming ?? ""} open onOpenChange={(o) => !o && setModal(null)} renaming={renaming} />}
      {editing !== null && (
        <SetEditDialog
          key={editing}
          setId={editing}
          summary={sets.find((s) => s.set === editing)}
          folders={folders}
          layers={layers}
          details={details?.(editing)}
          open
          onOpenChange={(o) => !o && setEditing(null)}
          onDuplicated={(copy) => {
            onDuplicated(copy);
            setEditing(copy.set);
          }}
        />
      )}
    </section>
  );
}
