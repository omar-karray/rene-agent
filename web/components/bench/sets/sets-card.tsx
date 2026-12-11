"use client";

import { ChevronDown, Eye, FileUp, Lock, MessagesSquare, PanelRight, Pencil, Plus, Sparkles } from "lucide-react";
import { useState } from "react";
import { GeneratorMark } from "@/components/generated";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useCanAct } from "@/app/console/_components/can-act";
import { actionTitle } from "@/lib/account";
import { ofSet } from "@/lib/bench-activity";
import { cn } from "@/lib/utils";
import { ActivityDot, useBenchActivity } from "../activity";
import { BENCH } from "../dictionary";
import { ActionHint } from "../action-hint";
import { setName, type Folder, type SetSummary } from "./api";
import { setGroups } from "./groups";
import { SetMarks } from "./set-marks";
import { SetMenu, type SetMenuAction } from "./set-menu";

/*
 * The question sets as the workbench's first card (owner, round 6: « the sets card shows the current folder, lets
 * the PO switch folder and pick a set in it; Manage sets and New set ▾ stay »). On top, « Set ▾ » for the set in use
 * (copy its id, Duplicate, the target's own actions, older versions), « Manage sets » (the side panel: every set by
 * folder, its actions, the folders) and « New set ▾ » (Generate, From a conversation, Import: each makes a draft in
 * the panel). Below, a compact folder selector (the folder of the set in use by default) and that folder's sets: a
 * row is its activity dot, its name and marks, its questions, its date; a click opens it in the workbench, its pencil
 * opens it in the panel's edit view.
 */

const W = BENCH.sets.card;
const F = BENCH.sets.folders;

/** What « New set ▾ » and a row's pencil ask the panel for. */
export type CardAsk = "manage" | "generate" | "conversation" | "import" | { edit: string };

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
          <SetMarks s={s} />
          <ActionHint hint={W.questionsHint(s.questions)}>
            <span className="ml-auto shrink-0 text-muted-foreground tabular-nums">{W.questions(s.questions)}</span>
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

export function SetsCard({
  sets,
  folders,
  setId,
  onPick,
  onAsk,
  onDuplicated,
  older,
  onOlder,
  menuActions,
}: {
  sets: SetSummary[];
  folders: Folder[];
  setId: string | null;
  onPick: (id: string) => void;
  /** The side panel, on the view asked for. */
  onAsk: (ask: CardAsk) => void;
  /** « Duplicate » wrote a copy: the page opens it. */
  onDuplicated: (copy: SetSummary) => void;
  /** The lead's older versions shown. */
  older: boolean;
  onOlder: (next: boolean) => void;
  /** The system under test's own actions in « Set ▾ » (René: « Resolve on today's state »). */
  menuActions?: SetMenuAction[];
}) {
  const canAct = useCanAct();
  const inUse = setId !== null ? sets.find((s) => s.set === setId) : undefined;
  const groups = setGroups(sets, folders, { older, inUse: setId });
  const home = groups.find((g) => g.sets.some((s) => s.set === setId))?.key ?? groups[0]?.key ?? null;
  // The folder picked here holds while the set in use stays; another set picked, its own folder shows.
  const [chosen, setChosen] = useState<{ key: string; at: string | null } | null>(null);
  const key = chosen !== null && chosen.at === setId && groups.some((g) => g.key === chosen.key) ? chosen.key : home;
  const group = groups.find((g) => g.key === key);
  const groupName = (k: string) => {
    const g = groups.find((x) => x.key === k);
    return g?.kind === "folder" ? (g.name as string) : g?.kind === "lead" ? F.lead : F.none;
  };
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
            onOlder={onOlder}
          />
        )}
        <span className="ml-auto" />
        <ActionHint hint={W.manageHint}>
          <Button size="sm" variant="outline" onClick={() => onAsk("manage")}>
            <PanelRight aria-hidden /> {W.manage}
          </Button>
        </ActionHint>
        {/* Not modal: the panel opens as the menu closes, and a modal menu would still hold the focus. */}
        <DropdownMenu modal={false}>
          <DropdownMenuTrigger asChild>
            <Button size="sm" variant="outline">
              <Plus aria-hidden /> {W.newSet} <ChevronDown aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuLabel className="text-[11px] font-normal text-muted-foreground">{W.draftsFirst}</DropdownMenuLabel>
            <DropdownMenuSeparator />
            <ActionHint hint={actionTitle(canAct)} wrap>
              <DropdownMenuItem disabled={!canAct} onSelect={() => onAsk("generate")}>
                <Sparkles className="text-gen" aria-hidden /> {W.generate}
              </DropdownMenuItem>
            </ActionHint>
            <ActionHint hint={actionTitle(canAct)} wrap>
              <DropdownMenuItem disabled={!canAct} onSelect={() => onAsk("conversation")}>
                <MessagesSquare aria-hidden /> {W.fromThread}
              </DropdownMenuItem>
            </ActionHint>
            <ActionHint hint={actionTitle(canAct)} wrap>
              <DropdownMenuItem disabled={!canAct} onSelect={() => onAsk("import")}>
                <FileUp aria-hidden /> {W.importSet}
              </DropdownMenuItem>
            </ActionHint>
          </DropdownMenuContent>
        </DropdownMenu>
      </header>

      {sets.length === 0 && folders.length === 0 ? (
        <p className="px-4 py-3 text-sm text-muted-foreground">{W.empty}</p>
      ) : (
        <div className="space-y-1 p-2">
          {key !== null && (
            <Select value={key} onValueChange={(k) => setChosen({ key: k, at: setId })}>
              <SelectTrigger size="sm" aria-label={W.folder} className="h-7 w-fit min-w-48 border-transparent px-2 text-xs shadow-none hover:bg-muted/60">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {groups.map((g) => (
                  <SelectItem key={g.key} value={g.key} className="text-xs">
                    {W.folderOption(groupName(g.key), g.sets.length)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
          <ul aria-label={W.list(key !== null ? groupName(key) : F.none)} className="scroll-thin max-h-64 space-y-px overflow-y-auto">
            {group && group.sets.length === 0 && <li className="px-2 py-1 text-xs text-muted-foreground">{W.emptyFolder}</li>}
            {group?.sets.map((s) => (
              <SetRow key={s.set} s={s} inUse={s.set === setId} onPick={() => onPick(s.set)} onEdit={() => onAsk({ edit: s.set })} />
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
