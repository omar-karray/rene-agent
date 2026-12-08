"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, FileUp, Lock, Plus, Sparkles } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import { GeneratorMark, GenModelChip } from "../_components/generated";
import { LAYER_LABEL, questionSetsApi, setName, type Imported, type QuestionSet, type SetSummary } from "./api";
import { CopyButton } from "./copy-button";
import { ImportDialog } from "./import-dialog";

/*
 * The question sets as the workbench's first card (lane D, one view): the set in use (picked from the list, its title
 * editable and copyable, its id copyable) on one line; unfolded, the generator's form as it was (`set-form.tsx`) and
 * how the set in use was made (the model, its cost, the state it read, what the checks dropped). « New set ▾ »
 * generates one (unfolds the form) or imports a set file (TC.25, `import-dialog.tsx`). A set the generator writes or
 * the import reads lands in the workbench below, ready to launch; the card then folds.
 */

const SELECT =
  "h-8 max-w-72 min-w-0 rounded-md border bg-background px-2 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50";
const TITLE_CHARS = 80; // api/app/questiongen/store.py

/** The set's title: the generator's words (amber spark) until the owner rewrites them; saved on Enter or blur. A
 * golden set's (the lead's, shipped with each release, ADR-074) is read-only, with a lock. */
function SetTitle({ qs, readOnly }: { qs: QuestionSet; readOnly: boolean }) {
  const queryClient = useQueryClient();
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
      {readOnly && <Lock className="size-3 shrink-0 text-muted-foreground" aria-label="golden set: read-only" role="img" />}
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
          readOnly
            ? "A golden set: the lead's, shipped with each release, read-only here so its sessions stay comparable"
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

/** How the set in use was made: the writer, its cost, the state it read, the PO's instruction, what was dropped. */
function SetDetails({ qs }: { qs: QuestionSet }) {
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
              dropped by the checks (twice), {d.angle}: <span lang="fr">{d.reason}</span>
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
      <p>
        The expected facts hold on the state the set was written on; the eval re-resolves them on its own:{" "}
        <code className="font-mono">make eval-assistant SET={qs.set}</code>.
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
  /** The generator's form and its progress. */
  children: ReactNode;
}) {
  const [importing, setImporting] = useState(false);
  const summaryOf = (id: string) => sets.find((s) => s.set === id);
  const inUse = setId !== null ? summaryOf(setId) : undefined;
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
            <select aria-label="Question set" className={SELECT} value={setId} onChange={(e) => onPick(e.target.value)}>
              {sets.map((s) => (
                <option key={s.set} value={s.set}>
                  {setName(s)} · {s.questions} questions{s.imported ? " · imported" : ""}
                </option>
              ))}
            </select>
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
            <span className="font-mono text-[11px] text-muted-foreground">{setId}</span>
            <CopyButton text={setId} label="Copy question set id" />
          </>
        ) : (
          <span className="text-sm text-muted-foreground">No question set yet: generate or import one.</span>
        )}
        {/* Not modal: the import dialog opens as the menu closes, and a modal menu would still hold the focus. */}
        <DropdownMenu modal={false}>
          <DropdownMenuTrigger asChild>
            <Button size="sm" variant="outline" className="ml-auto">
              <Plus aria-hidden /> New set <ChevronDown aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onSelect={() => !open && onToggle()} aria-controls="question-generator">
              <Sparkles className="text-gen" aria-hidden /> Generate set
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={() => setImporting(true)}>
              <FileUp aria-hidden /> Import set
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
      <div id="question-generator" hidden={!open} className="space-y-3 border-t p-3">
        {children}
        {current && <SetDetails qs={current} />}
      </div>
    </section>
  );
}
