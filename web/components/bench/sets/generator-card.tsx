"use client";

import { ChevronDown, ChevronRight, FileUp, MessagesSquare, Plus, Sparkles } from "lucide-react";
import { useState, type ReactNode } from "react";
import { GeneratorMark } from "@/components/generated";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useCanAct } from "@/app/console/_components/can-act";
import { actionTitle } from "@/lib/account";
import { ofSet } from "@/lib/bench-activity";
import { cn } from "@/lib/utils";
import { ActivityDot, useBenchActivity } from "../activity";
import { BENCH } from "../dictionary";
import { setName, type Imported, type QuestionSet, type SetSummary, type ThreadSetMade } from "./api";
import { ImportDialog } from "./import-dialog";
import { SetEditDialog, type LayerLabel } from "./set-edit-dialog";
import { SetMenu, type SetMenuAction } from "./set-menu";
import { SetTitle } from "./set-title";
import { ThreadDialog } from "./thread-dialog";

/*
 * The question sets as the workbench's first card (lane D, one view): the set in use (picked from the list, its title
 * editable) and « Set ▾ », its actions in one menu (`set-menu.tsx`: copy its id or title, Duplicate, Edit questions,
 * the system under test's own actions such as René's « Resolve on today's state », older versions), on one line;
 * unfolded, the generator's form (`children`, the system under test's) and how the set in use was made (`details`,
 * its too). « New set ▾ » generates one (unfolds the form), imports a set file (TC.25, `import-dialog.tsx`) or takes
 * one of the target's real conversations by its thread id (TC.31, `thread-dialog.tsx`: the set and its recorded
 * session). A set the generator writes, the import reads or a conversation gives lands in the workbench below, ready
 * to launch; the card then folds.
 *
 * A set with sessions running has a dot in the picker, and the picker shows it while that set is in use (TC.34 part 4):
 * green while a turn runs, orange while turns only wait, the counts on hover.
 */

const W = BENCH.sets.card;
const CHIP = "rounded border px-1.5 py-0.5 font-mono text-[10px] leading-none text-muted-foreground";

export function GeneratorCard({
  sets,
  setId,
  current,
  onPick,
  open,
  onToggle,
  onImported,
  onThreadSet,
  onDuplicated,
  menuActions,
  layerLabel,
  details,
  children,
}: {
  sets: SetSummary[];
  setId: string | null;
  /** The set in use, whole (null while it loads). */
  current: QuestionSet | null;
  onPick: (id: string) => void;
  open: boolean;
  onToggle: () => void;
  /** « Import set » wrote a new set: the page opens it. */
  onImported: (imported: Imported) => void;
  /** « From a conversation » wrote a new set and its recorded session: the page opens them. */
  onThreadSet: (made: ThreadSetMade) => void;
  /** « Duplicate » wrote a copy: the page opens it. */
  onDuplicated: (copy: SetSummary) => void;
  /** The system under test's own actions in « Set ▾ » (René: « Resolve on today's state »). */
  menuActions?: SetMenuAction[];
  /** A question's layer as the system under test names it (the questions' editor). */
  layerLabel?: LayerLabel;
  /** How the set in use was made, as the system under test says it: under the form, unfolded. */
  details?: ReactNode;
  /** The generator's form and its progress. */
  children: ReactNode;
}) {
  const canAct = useCanAct();
  const [importing, setImporting] = useState(false);
  const [fromThread, setFromThread] = useState(false);
  const [editing, setEditing] = useState(false);
  const [older, setOlder] = useState(false);
  const summaryOf = (id: string) => sets.find((s) => s.set === id);
  const inUse = setId !== null ? summaryOf(setId) : undefined;
  // The latest version of each lead source; the older ones on demand (the one in use always).
  const superseded = sets.filter((s) => s.superseded).length;
  const listed = sets.filter((s) => older || !s.superseded || s.set === setId);
  const activity = useBenchActivity().data ?? [];
  return (
    <section aria-label={BENCH.sets.label} className="rounded-xl border bg-background">
      <header className="flex flex-wrap items-center gap-2 px-3 py-2">
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-expanded={open}
          aria-controls="question-generator"
          aria-label={open ? W.fold : W.unfold}
          title={open ? W.foldTitle : W.unfoldTitle}
          onClick={onToggle}
          className="text-muted-foreground"
        >
          <ChevronRight aria-hidden className={cn("transition-transform motion-reduce:transition-none", open && "rotate-90")} />
        </Button>
        <GeneratorMark />
        {sets.length > 0 && setId !== null ? (
          <>
            <Select value={setId} onValueChange={onPick}>
              <SelectTrigger size="sm" aria-label={W.picker} className="max-w-72 min-w-0 text-xs">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {listed.map((s) => (
                  <SelectItem key={s.set} value={s.set} className="text-xs">
                    <ActivityDot activity={ofSet(activity, s.set)} />
                    <span className="min-w-0 truncate">
                      {W.option(setName(s), s.questions, {
                        imported: s.imported,
                        thread: Boolean(s.thread),
                        source: s.source,
                        version: s.version,
                        superseded: s.superseded,
                        copy: Boolean(s.copy_of),
                      })}
                    </span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {current && (
              <SetTitle key={`${current.set}:${current.title ?? ""}`} qs={current} readOnly={summaryOf(current.set)?.read_only ?? false} />
            )}
            {inUse?.imported && (
              <span className={CHIP} title={W.importedHint(inUse.imported_from ?? null)}>
                {W.imported}
              </span>
            )}
            {inUse?.thread && (
              <span className={CHIP} title={W.conversationHint(inUse.thread)}>
                {W.conversation}
              </span>
            )}
            <SetMenu
              setId={setId}
              title={current?.title ?? null}
              editable={Boolean(current && !inUse?.read_only && !current.from_thread)}
              onEdit={() => setEditing(true)}
              onDuplicated={onDuplicated}
              actions={menuActions}
              superseded={superseded}
              older={older}
              onOlder={setOlder}
            />
          </>
        ) : (
          <span className="text-sm text-muted-foreground">{W.empty}</span>
        )}
        <span className="ml-auto" />
        {/* Not modal: the import dialog opens as the menu closes, and a modal menu would still hold the focus. */}
        <DropdownMenu modal={false}>
          <DropdownMenuTrigger asChild>
            <Button size="sm" variant="outline">
              <Plus aria-hidden /> {W.newSet} <ChevronDown aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onSelect={() => !open && onToggle()} aria-controls="question-generator">
              <Sparkles className="text-gen" aria-hidden /> {W.generate}
            </DropdownMenuItem>
            <DropdownMenuItem disabled={!canAct} title={actionTitle(canAct)} onSelect={() => setImporting(true)}>
              <FileUp aria-hidden /> {W.importSet}
            </DropdownMenuItem>
            <DropdownMenuItem disabled={!canAct} title={actionTitle(canAct)} onSelect={() => setFromThread(true)}>
              <MessagesSquare aria-hidden /> {W.fromThread}
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </header>
      <ImportDialog
        open={importing}
        onOpenChange={setImporting}
        onImported={(imported) => {
          setImporting(false);
          onImported(imported);
        }}
      />
      <ThreadDialog
        open={fromThread}
        onOpenChange={setFromThread}
        onMade={(made) => {
          setFromThread(false);
          onThreadSet(made);
        }}
      />
      {current && editing && <SetEditDialog qs={current} open={editing} onOpenChange={setEditing} layerLabel={layerLabel} />}
      <div id="question-generator" hidden={!open} className="space-y-3 border-t p-3">
        {children}
        {current && details}
      </div>
    </section>
  );
}
