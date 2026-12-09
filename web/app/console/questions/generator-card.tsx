"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, FileUp, Lock, MessagesSquare, Pencil, Plus, Sparkles } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ofSet } from "@/lib/bench-activity";
import { actionTitle, READ_ONLY_TITLE } from "@/lib/account";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "../_components/can-act";
import { GeneratorMark, GenModelChip } from "../_components/generated";
import {
  LAYER_LABEL,
  questionSetsApi,
  setName,
  type Imported,
  type QuestionSet,
  type ResolvedSet,
  type SetSummary,
  type ThreadSetMade,
} from "./api";
import { ActivityDot, useBenchActivity } from "./bench-activity";
import { CopyButton } from "./copy-button";
import { ImportDialog } from "./import-dialog";
import { DuplicateButton, ResolveButton } from "./lead-sets";
import { SetEditDialog } from "./set-edit-dialog";
import { ThreadDialog } from "./thread-dialog";

/*
 * The question sets as the workbench's first card (lane D, one view): the set in use (picked from the list, its title
 * editable and copyable, its id copyable) on one line; unfolded, the generator's form as it was (`set-form.tsx`) and
 * how the set in use was made (the model, its cost, the state it read, what the checks dropped). « New set ▾ »
 * generates one (unfolds the form), imports a set file (TC.25, `import-dialog.tsx`) or takes one of René's real
 * conversations by its thread id (TC.31, `thread-dialog.tsx`). A set the generator writes, the import reads or a
 * conversation gives lands in the workbench below, ready to launch; the card then folds.
 *
 * The lead's sets (TC.32, `lead-sets.tsx`): « Resolve on today's state » writes each lead source's next version; the
 * picker shows the latest of each (« older versions » shows the rest). « Duplicate » copies the set in use, and a set
 * that is not the lead's takes « Edit questions » (`set-edit-dialog.tsx`).
 *
 * A set with sessions running has a dot in the picker, and the picker shows it while that set is in use (TC.34 part 4,
 * `bench-activity.tsx`): green while a turn runs, orange while turns only wait, the counts per chat on hover.
 */

const TITLE_CHARS = 80; // api/app/questiongen/store.py

/** The set's title: the generator's words (amber spark) until the owner rewrites them; saved on Enter or blur. The
 * lead's sets (golden, shipped with each release, ADR-074; a lead source resolved, TC.32) are read-only, with a lock. */
function SetTitle({ qs, readOnly: lead }: { qs: QuestionSet; readOnly: boolean }) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const readOnly = lead || !canAct;
  const [value, setValue] = useState(qs.title ?? "");
  const rename = useMutation({
    mutationFn: (title: string | null) => questionSetsApi.rename(qs.set, title),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["question-sets"] }),
  });
  const trimmed = value.trim().replace(/\s+/g, " ");
  const commit = () => {
    if (trimmed !== (qs.title ?? "")) rename.mutate(trimmed || null);
  };
  const generated = qs.title !== null && !qs.title_edited;
  return (
    <span className="flex min-w-0 flex-1 items-center gap-1">
      {generated && <Sparkles className="size-3 shrink-0 text-gen" aria-label="written by the generator" role="img" />}
      {lead && <Lock className="size-3 shrink-0 text-muted-foreground" aria-label="the lead's set: read-only" role="img" />}
      <input
        lang="fr"
        value={value}
        maxLength={TITLE_CHARS}
        readOnly={readOnly}
        onChange={(e) => setValue(e.target.value)}
        onBlur={() => !readOnly && commit()}
        onKeyDown={(e) => {
          if (e.key === "Enter") e.currentTarget.blur();
        }}
        placeholder="No title: its id names it"
        aria-label="Question set title"
        title={
          !canAct
            ? READ_ONLY_TITLE
            : lead
            ? "The lead's set: read-only here so its sessions stay comparable; « Duplicate » makes a copy you can edit"
            : (rename.error?.message ?? "Edit the title; Enter or leaving the field saves it")
        }
        className={cn(
          "h-7 min-w-40 flex-1 rounded-md border border-transparent bg-transparent px-1.5 text-sm font-medium outline-none hover:border-border focus-visible:border-border focus-visible:ring-2 focus-visible:ring-ring/50",
          rename.error && "border-bad",
        )}
      />
      {qs.title && <CopyButton text={qs.title} label="Copy question set title" />}
    </span>
  );
}

/** Where a set from a conversation came from (TC.31): its thread, and what its sessions do with it. */
function ThreadDetails({ qs }: { qs: QuestionSet }) {
  const source = qs.from_thread;
  if (!source) return null;
  const recorded = qs.questions.filter((q) => q.recorded).length;
  return (
    <section aria-label="The set in use" className="space-y-1 rounded-xl border bg-muted/20 px-4 py-3 text-xs text-muted-foreground">
      <p className="flex flex-wrap items-center gap-x-2 gap-y-1">
        Taken from the conversation <code className="font-mono text-foreground">{source.thread_id}</code>
        <CopyButton text={source.thread_id} label="Copy the thread id" />
        {source.title && (
          <q lang="fr" className="text-foreground">
            {source.title}
          </q>
        )}
      </p>
      <p>
        {recorded} of {qs.questions.length} messages with René&apos;s recorded answer ({qs.model}), shown as René A in every
        session, never asked again. René B replays the messages in one conversation, each from the screen it was sent from.
        Code expects nothing of these questions: your verdicts judge them.
      </p>
    </section>
  );
}

/** A lead source resolved on a state (TC.32): which file, which version, when; or the set a copy came from. */
function Lineage({ qs }: { qs: QuestionSet }) {
  if (qs.source) {
    return (
      <p>
        Version {qs.source.version} of <code className="font-mono text-foreground">{qs.source.path}</code>, resolved by code on{" "}
        {new Date(qs.source.resolved_at).toLocaleString("en-GB")}
        {qs.source.supersedes && (
          <>
            {" "}
            (supersedes <code className="font-mono">{qs.source.supersedes}</code>)
          </>
        )}
        . Read-only: « Resolve on today&apos;s state » writes the next version; « Duplicate » makes a copy to edit.
      </p>
    );
  }
  if (qs.copy_of) {
    return (
      <p>
        A copy of <code className="font-mono text-foreground">{qs.copy_of}</code>, yours to edit: its sessions are scored on the
        copy as it is now.
      </p>
    );
  }
  return null;
}

/** How the set in use was made: the writer, its cost, the state it read, the PO's instruction, what was dropped. */
function SetDetails({ qs }: { qs: QuestionSet }) {
  if (qs.from_thread) return <ThreadDetails qs={qs} />;
  const tokens =
    qs.usage.input_tokens === null || qs.usage.output_tokens === null
      ? "tokens not reported"
      : `${qs.usage.input_tokens.toLocaleString("en")} in · ${qs.usage.output_tokens.toLocaleString("en")} out`;
  return (
    <section aria-label="The set in use" className="space-y-2 rounded-xl border bg-muted/20 px-4 py-3 text-xs text-muted-foreground">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 tabular-nums">
        <GenModelChip provider={qs.provider} model={qs.model} />
        <span>
          {qs.usage.calls} calls · {tokens} · {qs.seconds.toFixed(1)} s · seed {qs.settings.seed}
        </span>
        <span>
          written on analysis run {qs.state.analysis_run ?? "—"} · prioritize run {qs.state.prioritize_run ?? "—"} ·{" "}
          {qs.state.feedback} feedback, {qs.state.ranked} ranked requests
        </span>
        <span className="font-mono">
          {Object.entries(qs.prompts)
            .map(([name, version]) => `${name} v${version}`)
            .join(" · ")}
        </span>
      </div>
      {(qs.settings.categories || qs.settings.tools || (qs.settings.subjects ?? []).length > 0 || (qs.settings.follow_ups ?? 0) > 0) && (
        <p className="flex flex-wrap gap-x-4 gap-y-1">
          <span className="text-[11px] tracking-wide uppercase">Aimed at</span>
          {qs.settings.categories && <span>categories {qs.settings.categories.join(" · ")}</span>}
          {qs.settings.tools && <span className="font-mono">{qs.settings.tools.join(" · ")}</span>}
          {(qs.settings.subjects ?? []).length > 0 && <span className="font-mono">{qs.settings.subjects.join(" · ")}</span>}
          {(qs.settings.follow_ups ?? 0) > 0 && <span>{qs.settings.follow_ups} follow-ups asked</span>}
        </p>
      )}
      {qs.settings.instruction && (
        <p className="text-foreground">
          <span className="mr-2 text-[11px] tracking-wide text-muted-foreground uppercase">Instruction</span>
          <q lang="fr">{qs.settings.instruction}</q>
        </p>
      )}
      {(qs.shortfall.length > 0 || qs.dropped.length > 0) && (
        <ul className="space-y-0.5 text-warn">
          {qs.shortfall.map((s) => (
            <li key={s.layer}>
              {s.layer === "follow_up" ? "Follow-ups" : LAYER_LABEL[s.layer]}: {s.got} of {s.asked} asked (the data and the
              filters hold no more objects for it)
            </li>
          ))}
          {qs.dropped.map((d) => (
            <li key={d.index}>
              {qs.source ? "not resolved" : "dropped by the checks (twice)"}, {d.angle}: <span lang="fr">{d.reason}</span>
            </li>
          ))}
        </ul>
      )}
      {qs.imported_from && (
        <p>
          Imported from{" "}
          {qs.imported_from.set ? <code className="font-mono">{qs.imported_from.set}</code> : "a file without a set id"}
          {qs.imported_from.provider && ` (${qs.imported_from.provider})`}: its expected figures and cites are the
          file&apos;s, as written, not recomputed on this state.
        </p>
      )}
      <Lineage qs={qs} />
      <p>
        The expected facts hold on the state the set was written on. The same set runs from a terminal, as a session of
        this workbench: <code className="font-mono">make eval-assistant SET={qs.source?.key ?? qs.set}</code>.
      </p>
    </section>
  );
}

export function GeneratorCard({
  sets,
  setId,
  current,
  onPick,
  open,
  onToggle,
  onImported,
  onThreadSet,
  onResolved,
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
  /** « From a conversation » wrote a new set: the page opens it. */
  onThreadSet: (made: ThreadSetMade) => void;
  /** « Resolve on today's state » wrote each lead source's next version; « Duplicate » a copy (`resolved` null). */
  onResolved: (resolved: ResolvedSet[] | null, open: string) => void;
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
    <section aria-label="Question sets" className="rounded-xl border bg-background">
      <header className="flex flex-wrap items-center gap-2 px-3 py-2">
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-expanded={open}
          aria-controls="question-generator"
          aria-label={open ? "Fold the generator" : "Unfold the generator: write a new set, see how this one was made"}
          title={open ? "Fold the generator" : "Write a new set, see how this one was made"}
          onClick={onToggle}
          className="text-muted-foreground"
        >
          <ChevronRight aria-hidden className={cn("transition-transform motion-reduce:transition-none", open && "rotate-90")} />
        </Button>
        <GeneratorMark />
        {sets.length > 0 && setId !== null ? (
          <>
            <Select value={setId} onValueChange={onPick}>
              <SelectTrigger size="sm" aria-label="Question set" className="max-w-72 min-w-0 text-xs">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {listed.map((s) => (
                  <SelectItem key={s.set} value={s.set} className="text-xs">
                    <ActivityDot chats={ofSet(activity, s.set)} />
                    <span className="min-w-0 truncate">
                      {setName(s)} · {s.questions} questions{s.imported ? " · imported" : ""}
                      {s.thread ? " · conversation" : ""}
                      {s.source ? ` · ${s.source} v${s.version}` : ""}
                      {s.superseded ? " · superseded" : ""}
                      {s.copy_of ? " · copy" : ""}
                    </span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {superseded > 0 && (
              <label className="flex items-center gap-1 text-[11px] text-muted-foreground" title="Earlier versions of the lead's sets, kept with their sessions">
                <input type="checkbox" className="accent-foreground" checked={older} onChange={(e) => setOlder(e.target.checked)} />
                older versions ({superseded})
              </label>
            )}
            {current && (
              <SetTitle
                key={`${current.set}:${current.title ?? ""}`}
                qs={current}
                readOnly={summaryOf(current.set)?.read_only ?? false}
              />
            )}
            {inUse?.imported && (
              <span
                className="rounded border px-1.5 py-0.5 font-mono text-[10px] leading-none text-muted-foreground"
                title={`Imported${inUse.imported_from ? ` from ${inUse.imported_from}` : ""}: its expected facts are the file's, as written`}
              >
                imported
              </span>
            )}
            {inUse?.thread && (
              <span
                className="rounded border px-1.5 py-0.5 font-mono text-[10px] leading-none text-muted-foreground"
                title={`Taken from the conversation ${inUse.thread}: René A is its recording`}
              >
                conversation
              </span>
            )}
            <span className="font-mono text-[11px] text-muted-foreground">{setId}</span>
            <CopyButton text={setId} label="Copy question set id" />
            <DuplicateButton setId={setId} onDuplicated={(copy) => onResolved(null, copy.set)} />
            {current && !inUse?.read_only && !current.from_thread && (
              <Button
                size="sm"
                variant="outline"
                disabled={!canAct}
                title={actionTitle(canAct)}
                className={cn(!canAct && READ_ONLY_HOVER)}
                onClick={() => setEditing(true)}
              >
                <Pencil aria-hidden /> Edit questions
              </Button>
            )}
          </>
        ) : (
          <span className="text-sm text-muted-foreground">No question set yet: generate or import one.</span>
        )}
        <span className="ml-auto" />
        <ResolveButton onResolved={(resolved) => resolved[0] && onResolved(resolved, resolved[0].set.set)} />
        {/* Not modal: the import dialog opens as the menu closes, and a modal menu would still hold the focus. */}
        <DropdownMenu modal={false}>
          <DropdownMenuTrigger asChild>
            <Button size="sm" variant="outline">
              <Plus aria-hidden /> New set <ChevronDown aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onSelect={() => !open && onToggle()} aria-controls="question-generator">
              <Sparkles className="text-gen" aria-hidden /> Generate set
            </DropdownMenuItem>
            <DropdownMenuItem disabled={!canAct} title={actionTitle(canAct)} onSelect={() => setImporting(true)}>
              <FileUp aria-hidden /> Import set
            </DropdownMenuItem>
            <DropdownMenuItem disabled={!canAct} title={actionTitle(canAct)} onSelect={() => setFromThread(true)}>
              <MessagesSquare aria-hidden /> From a conversation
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
      {current && editing && <SetEditDialog qs={current} open={editing} onOpenChange={setEditing} />}
      <div id="question-generator" hidden={!open} className="space-y-3 border-t p-3">
        {children}
        {current && <SetDetails qs={current} />}
      </div>
    </section>
  );
}
