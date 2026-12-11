"use client";

import { ChevronDown, FileUp, Folder as FolderIcon, MessagesSquare, Plus, Sparkles } from "lucide-react";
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
import { useCanAct } from "@/app/console/_components/can-act";
import { actionTitle } from "@/lib/account";
import { ofSet } from "@/lib/bench-activity";
import { ActivityDot, useBenchActivity } from "../activity";
import { BENCH } from "../dictionary";
import { ActionHint } from "../action-hint";
import type { SetSummary } from "./api";
import { SetMarks } from "./set-marks";
import { SetMenu, type SetMenuAction } from "./set-menu";

/*
 * The question sets as the workbench's first card (owner, round 8: « the card only shows the loaded set; loading a
 * set goes through the modal »). One line. A set loaded: its name, which opens its menu (copy its id or title, Edit
 * set, Duplicate, the target's own actions, older versions), then quiet facts (its questions, its marks, its folder),
 * then « Load a set… » (the manager, on the loaded set) and « New set ▾ » (Generate, From a conversation, Import:
 * each makes a draft in the modal). No set loaded (a first visit): one sentence, « Load a set… » as the primary.
 */

const W = BENCH.sets.card;

/** What « New set ▾ », « Load a set… » and « Edit set » ask the sets dialog for. */
export type CardAsk = "manage" | "generate" | "conversation" | "import" | { edit: string };

export function SetsCard({
  loaded,
  folderName,
  onAsk,
  onDuplicated,
  superseded,
  older,
  onOlder,
  menuActions,
}: {
  /** The set loaded in the workbench; null: none yet. */
  loaded: SetSummary | null;
  /** Where the loaded set lives: its folder, « Lead sets » or « Not in a folder ». */
  folderName: string | null;
  /** The sets dialog, on the view asked for. */
  onAsk: (ask: CardAsk) => void;
  /** « Duplicate » wrote a copy: the page loads it. */
  onDuplicated: (copy: SetSummary) => void;
  /** How many older versions of the lead's sets the manager hides; 0: no such entry. */
  superseded: number;
  older: boolean;
  onOlder: (next: boolean) => void;
  /** The system under test's own actions in the set's menu (René: « Resolve on today's state »). */
  menuActions?: SetMenuAction[];
}) {
  return (
    <section aria-label={BENCH.sets.label} className="rounded-xl border bg-background" data-loaded={loaded?.set ?? ""}>
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5 py-2 pr-3 pl-3">
        <GeneratorMark />
        {loaded ? (
          <>
            <LoadedDot setId={loaded.set} />
            <SetMenu
              set={loaded}
              onEdit={loaded.read_only ? undefined : () => onAsk({ edit: loaded.set })}
              onDuplicated={onDuplicated}
              actions={menuActions}
              superseded={superseded}
              older={older}
              onOlder={onOlder}
            />
            <span className="flex min-w-0 items-center gap-1.5 text-xs text-muted-foreground">
              <span className="tabular-nums">{W.questions(loaded.questions)}</span>
              <SetMarks s={loaded} />
              {folderName && (
                <span className="flex min-w-0 items-center gap-1" data-folder>
                  <FolderIcon className="size-3 shrink-0" aria-hidden />
                  <span lang="fr" className="truncate">
                    {folderName}
                  </span>
                </span>
              )}
            </span>
          </>
        ) : (
          <p className="text-sm text-muted-foreground">{W.noSet}</p>
        )}
        <span className="ml-auto" />
        <Button size="sm" variant={loaded ? "outline" : "default"} onClick={() => onAsk("manage")} data-load>
          {W.load}
        </Button>
        <NewSetMenu onAsk={onAsk} />
      </div>
    </section>
  );
}

/** The loaded set's activity (a session running on it), before its name; nothing when idle. */
function LoadedDot({ setId }: { setId: string }) {
  return <ActivityDot activity={ofSet(useBenchActivity().data ?? [], setId)} />;
}

/** « New set ▾ »: Generate, From a conversation, Import; each opens its view in the sets dialog. */
function NewSetMenu({ onAsk }: { onAsk: (ask: CardAsk) => void }) {
  const canAct = useCanAct();
  return (
    // Not modal: the dialog opens as the menu closes, and a modal menu would still hold the focus.
    <DropdownMenu modal={false}>
      <DropdownMenuTrigger asChild>
        <Button size="sm" variant="outline">
          <Plus aria-hidden /> {W.newSet} <ChevronDown aria-hidden />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuLabel className="text-[11px] font-normal text-muted-foreground">{W.draftsFirst}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        <ActionHint hint={actionTitle(canAct)} wrap className="flex flex-col">
          <DropdownMenuItem disabled={!canAct} onSelect={() => onAsk("generate")}>
            <Sparkles className="text-gen" aria-hidden /> {W.generate}
          </DropdownMenuItem>
        </ActionHint>
        <ActionHint hint={actionTitle(canAct)} wrap className="flex flex-col">
          <DropdownMenuItem disabled={!canAct} onSelect={() => onAsk("conversation")}>
            <MessagesSquare aria-hidden /> {W.fromThread}
          </DropdownMenuItem>
        </ActionHint>
        <ActionHint hint={actionTitle(canAct)} wrap className="flex flex-col">
          <DropdownMenuItem disabled={!canAct} onSelect={() => onAsk("import")}>
            <FileUp aria-hidden /> {W.importSet}
          </DropdownMenuItem>
        </ActionHint>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
