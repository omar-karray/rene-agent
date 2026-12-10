"use client";

import { useMutation, useQueries, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ListFilter, RotateCw, SlidersHorizontal, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { actionTitle } from "@/lib/account";
import {
  DEFAULT_RELAUNCH,
  counts,
  keysOf,
  mergePresets,
  onlyOf,
  orderedCells,
  presetCells,
  presetCount,
  skippedLine,
  splitSyntax,
  type CellRef,
  type PresetView,
  type RelaunchOptions,
  type SelectionSlot,
  type Skip,
} from "@/lib/bench-selection";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "@/app/console/_components/can-act";
import { benchApi, type Relaunched } from "../api";
import { BENCH } from "../dictionary";

const W = BENCH.workbench.selection;

/*
 * Relaunch any selection (TC.34 part 2): one calm bar above the questions. The PO ticks cells (a checkbox per question
 * and pane, on each question's line), or fills them from « Select » (each preset with its counts, per pane or both,
 * read by the API from code's score of each pane's session: not answered, fail, partial, not pass, not asked, all), or
 * types the short syntax in the field (`q01:a q05 q07-q09`, `fail:a`; Enter resolves it, each pane's part by its
 * session, the API saying why when it names nothing). The bar says « 5 turns: 2 in A, 3 in B »; « Relaunch » asks each
 * pane's cells in its session, on its model, with its options: as a launch asks (alone, or the next turn of the
 * session's conversation) or each after the questions it follows in a new conversation; this session or a new one; the
 * questions that write only on the opt-in. Cells queued or running, a question that writes without the opt-in:
 * skipped, said with why.
 */

/** The bar's state, held by the workbench: the cells ticked (keys « q05:b ») and the field's words. */
export type BenchSelection = { cells: ReadonlySet<string>; text: string };
export const NO_SELECTION: BenchSelection = { cells: new Set(), text: "" };

/** A pane the bar may relaunch in: its session, and whether its mode can replay. */
export type SelectionPane = { slot: SelectionSlot; sessionId: number; conversation: boolean; recorded: boolean };

export function SelectionBar({
  panes,
  questionIds,
  version,
  selection,
  onSelection,
  writes,
  onSession,
}: {
  /** The panes showing a session. */
  panes: SelectionPane[];
  questionIds: string[];
  /** Moves when an answer moves: the presets are read again. */
  version: string;
  selection: BenchSelection;
  onSelection: (next: BenchSelection) => void;
  /** The set's questions that write: the opt-in shows only when there are some. */
  writes: number;
  /** A relaunch into a new session: the pane opens it. */
  onSession: (slot: SelectionSlot, id: number) => void;
}) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const [options, setOptions] = useState<RelaunchOptions>(DEFAULT_RELAUNCH);
  const read = useQueries({
    queries: panes.map((p) => ({
      queryKey: ["bench", "selection", p.sessionId, version],
      queryFn: () => benchApi.selection(p.sessionId),
      placeholderData: <T,>(previous: T) => previous,
    })),
  });
  const presets = mergePresets(Object.fromEntries(panes.map((p, i) => [p.slot, read[i]?.data?.presets ?? []])));
  const slots = panes.map((p) => p.slot);
  const typed = useMutation({
    mutationFn: async (text: string) => {
      const parts = splitSyntax(text, slots);
      const found: CellRef[] = [];
      const skipped: Skip[] = [];
      for (const p of panes) {
        const only = parts[p.slot];
        if (!only) continue;
        const view = await benchApi.selection(p.sessionId, only);
        found.push(...(view.resolved?.questions ?? []).map((question) => ({ question, slot: p.slot })));
        skipped.push(...(view.resolved?.skipped ?? []).map((s) => ({ question: s.question, slot: p.slot, why: s.why })));
      }
      return { found, skipped };
    },
    onSuccess: ({ found }, text) => onSelection({ cells: keysOf(found), text }),
  });
  const cells = orderedCells(selection.cells, questionIds);
  const relaunch = useMutation({
    mutationFn: async () => {
      const done: { slot: SelectionSlot; made: Relaunched }[] = [];
      for (const p of panes) {
        const only = onlyOf(cells, p.slot);
        if (!only) continue;
        const made = await benchApi.relaunch(p.sessionId, {
          only,
          replay: options.replay && p.conversation,
          new_session: options.newSession,
          writes: options.writes,
        });
        done.push({ slot: p.slot, made });
      }
      return done;
    },
    onSuccess: (done) => {
      onSelection(NO_SELECTION);
      for (const { slot, made } of done) {
        void queryClient.invalidateQueries({ queryKey: ["bench", "session", made.session.id] });
        if (panes.find((p) => p.slot === slot)?.sessionId !== made.session.id) onSession(slot, made.session.id);
      }
      void queryClient.invalidateQueries({ queryKey: ["bench", "sessions"] });
    },
  });
  const pick = (preset: PresetView, slot: SelectionSlot | null) => {
    typed.reset();
    onSelection({ cells: keysOf(presetCells(preset, slot)), text: slot ? `${preset.name}:${slot}` : preset.name });
  };
  const recordedCells = cells.filter((c) => panes.find((p) => p.slot === c.slot)?.recorded && !options.newSession);
  const done = relaunch.data;
  const said = typed.data?.skipped.length ? skippedLine(typed.data.skipped) : null;
  const error = typed.error ?? relaunch.error ?? read.find((r) => r.error)?.error ?? null;
  const n = counts(cells);
  const doneSkipped = done?.flatMap(({ slot, made }) => made.skipped.map((s) => ({ question: s.question, slot, why: s.why }))) ?? [];
  return (
    <div className="space-y-1 border-t px-4 py-1.5 text-xs" aria-label={W.label}>
      <div className="flex min-h-7 flex-wrap items-center gap-x-2 gap-y-1">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button size="xs" variant="outline" disabled={panes.length === 0 || read.some((r) => !r.data)}>
              <ListFilter aria-hidden /> {W.select} <ChevronDown aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start" className="min-w-72">
            <DropdownMenuLabel className="text-[11px] font-normal text-muted-foreground">{W.presetsHead}</DropdownMenuLabel>
            {presets.map((p) => (
              <PresetRow key={p.name} preset={p} slots={slots} onPick={pick} />
            ))}
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={() => onSelection(NO_SELECTION)}>{W.clear}</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
        <form
          className="min-w-40 flex-1"
          onSubmit={(e) => {
            e.preventDefault();
            if (selection.text.trim()) typed.mutate(selection.text.trim());
          }}
        >
          <input
            value={selection.text}
            onChange={(e) => {
              typed.reset();
              onSelection({ ...selection, text: e.target.value });
            }}
            placeholder={W.placeholder}
            aria-label={W.field}
            aria-invalid={typed.isError}
            title={W.fieldHint}
            className="h-6 w-full rounded border bg-background px-1.5 font-mono text-[11px] outline-none focus-visible:ring-2 focus-visible:ring-ring/50 aria-invalid:border-bad"
          />
        </form>
        <span className="shrink-0 text-muted-foreground tabular-nums" aria-live="polite">
          {W.summary(n.total, n.a, n.b)}
        </span>
        {cells.length > 0 && (
          <Button size="icon-xs" variant="ghost" aria-label={W.clear} title={W.clear} onClick={() => onSelection(NO_SELECTION)}>
            <X aria-hidden />
          </Button>
        )}
        <RelaunchOptionsButton value={options} onChange={setOptions} replayable={panes.some((p) => p.conversation)} writes={writes} />
        <Button
          size="xs"
          variant="outline"
          disabled={cells.length === 0 || recordedCells.length > 0 || relaunch.isPending || !canAct}
          className={cn(!canAct && READ_ONLY_HOVER)}
          title={actionTitle(
            canAct,
            cells.length === 0 ? W.nothing : recordedCells.length > 0 ? W.recorded : W.relaunchHint(W.summary(n.total, n.a, n.b)),
          )}
          onClick={() => relaunch.mutate()}
        >
          <RotateCw aria-hidden /> {W.relaunch}
        </Button>
      </div>
      {error && <p className="text-bad">{error.message}</p>}
      {said && <p className="text-muted-foreground">{said}</p>}
      {done && done.length > 0 && (
        <p className="text-muted-foreground">
          {done.map(({ slot, made }) => W.queued(slot, made.queued, made.followed.length, made.session.name)).join(" · ")}
          {skippedLine(doneSkipped) && ` · ${skippedLine(doneSkipped)}`}
        </p>
      )}
    </div>
  );
}

/** A preset of the menu: its words, then its count in both panes and in each, each a choice. */
function PresetRow({
  preset,
  slots,
  onPick,
}: {
  preset: PresetView;
  slots: SelectionSlot[];
  onPick: (p: PresetView, slot: SelectionSlot | null) => void;
}) {
  const choices: (SelectionSlot | null)[] = slots.length > 1 ? [null, ...slots] : slots;
  return (
    <div className="flex items-center gap-1 px-2 py-0.5">
      <span className="flex-1 text-xs" title={preset.pending ? W.busyHint(preset.pending) : undefined}>
        {preset.label}
        {preset.pending > 0 && <span className="text-muted-foreground"> · {W.busy(preset.pending)}</span>}
      </span>
      {choices.map((slot) => {
        const n = presetCount(preset, slot);
        return (
          <DropdownMenuItem
            key={slot ?? "both"}
            disabled={n === 0}
            onSelect={() => onPick(preset, slot)}
            className="justify-end px-1.5 py-0.5 font-mono text-[11px] tabular-nums"
            aria-label={W.presetChoice(preset.label, slot, n)}
          >
            <span className="text-muted-foreground">{slot ? slot.toUpperCase() : W.both}</span> {n}
          </DropdownMenuItem>
        );
      })}
    </div>
  );
}

function RelaunchOptionsButton({
  value,
  onChange,
  replayable,
  writes,
}: {
  value: RelaunchOptions;
  onChange: (next: RelaunchOptions) => void;
  /** A pane's session is in conversation: a replay may ask in a new conversation. */
  replayable: boolean;
  writes: number;
}) {
  const changed = value.replay || value.newSession || value.writes;
  const radio = "mt-0.5 accent-foreground";
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button size="icon-xs" variant={changed ? "secondary" : "ghost"} aria-label={W.options} title={W.optionsHint}>
          <SlidersHorizontal aria-hidden />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80 space-y-2 text-xs">
        <fieldset className="space-y-1">
          <legend className="font-medium">{W.how}</legend>
          <label className="flex items-start gap-2">
            <input type="radio" name="relaunch-how" className={radio} checked={!value.replay} onChange={() => onChange({ ...value, replay: false })} />
            <span>{W.asLaunched}</span>
          </label>
          <label className="flex items-start gap-2">
            <input
              type="radio"
              name="relaunch-how"
              className={radio}
              checked={value.replay}
              disabled={!replayable}
              onChange={() => onChange({ ...value, replay: true })}
            />
            <span>{replayable ? W.replay : W.replayOff}</span>
          </label>
        </fieldset>
        <fieldset className="space-y-1">
          <legend className="font-medium">{W.where}</legend>
          <label className="flex items-start gap-2">
            <input type="radio" name="relaunch-where" className={radio} checked={!value.newSession} onChange={() => onChange({ ...value, newSession: false })} />
            <span>{W.thisSession}</span>
          </label>
          <label className="flex items-start gap-2">
            <input type="radio" name="relaunch-where" className={radio} checked={value.newSession} onChange={() => onChange({ ...value, newSession: true })} />
            <span>{W.newSession}</span>
          </label>
        </fieldset>
        {writes > 0 && (
          <label className="flex items-start gap-2">
            <input type="checkbox" className={radio} checked={value.writes} onChange={(e) => onChange({ ...value, writes: e.target.checked })} />
            <span>{W.writes}</span>
          </label>
        )}
      </PopoverContent>
    </Popover>
  );
}
