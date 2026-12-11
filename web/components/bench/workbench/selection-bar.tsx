"use client";

import { useMutation, useQueries } from "@tanstack/react-query";
import { ChevronDown, ListFilter, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  counts,
  keysOf,
  mergePresets,
  orderedCells,
  presetCells,
  presetCount,
  skippedLine,
  splitSyntax,
  type CellRef,
  type PresetView,
  type SelectionSlot,
  type Skip,
} from "@/lib/bench-selection";
import { benchApi } from "../api";
import { BENCH } from "../dictionary";
import { ActionHint } from "../action-hint";

const W = BENCH.workbench.selection;

/*
 * What to relaunch (TC.34 part 2): one calm bar above the questions that builds the selection; each chat's « Relaunch »
 * sits in its session's row of the Sessions card, with that session's options (owner, 2026-12-11: the run controls
 * belong to the session). The PO ticks a question's chip for a chat on its line, or fills the ticks from « Select »
 * (each preset with its counts, per chat or both, read by the API from code's score of each chat's session: not
 * answered, fail, partial, not pass, not asked, all), or types the short syntax in the field (`q01:a q05 q07-q09`,
 * `fail:a`; Enter resolves it, each chat's part by its session, the API saying why when it names nothing). The bar
 * says « 5 turns: 2 in A, 3 in B ».
 */

/** The bar's state, held by the workbench: the cells ticked (keys « q05:b ») and the field's words. */
export type BenchSelection = { cells: ReadonlySet<string>; text: string };
export const NO_SELECTION: BenchSelection = { cells: new Set(), text: "" };

/** A chat the bar may select in: its session. */
export type SelectionPane = { slot: SelectionSlot; sessionId: number };

export function SelectionBar({
  panes,
  questionIds,
  version,
  selection,
  onSelection,
}: {
  /** The chats showing a session. */
  panes: SelectionPane[];
  questionIds: string[];
  /** Moves when an answer moves: the presets are read again. */
  version: string;
  selection: BenchSelection;
  onSelection: (next: BenchSelection) => void;
}) {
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
  const pick = (preset: PresetView, slot: SelectionSlot | null) => {
    typed.reset();
    onSelection({ cells: keysOf(presetCells(preset, slot)), text: slot ? `${preset.name}:${slot}` : preset.name });
  };
  const said = typed.data?.skipped.length ? skippedLine(typed.data.skipped) : null;
  const error = typed.error ?? read.find((r) => r.error)?.error ?? null;
  const n = counts(cells);
  return (
    <div className="space-y-1 border-t px-4 py-1.5 text-xs" aria-label={W.label}>
      <div className="flex min-h-7 flex-wrap items-center gap-x-2 gap-y-1">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <ActionHint hint={W.selectHint} wrap>
              <Button size="xs" variant="outline" disabled={panes.length === 0 || read.some((r) => !r.data)}>
                <ListFilter aria-hidden /> {W.select} <ChevronDown aria-hidden />
              </Button>
            </ActionHint>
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
          <ActionHint hint={W.fieldHint}>
            <input
              value={selection.text}
              onChange={(e) => {
                typed.reset();
                onSelection({ ...selection, text: e.target.value });
              }}
              placeholder={W.placeholder}
              aria-label={W.field}
              aria-invalid={typed.isError}
              className="h-6 w-full rounded border bg-background px-1.5 font-mono text-[11px] outline-none focus-visible:ring-2 focus-visible:ring-ring/50 aria-invalid:border-bad"
            />
          </ActionHint>
        </form>
        <ActionHint hint={cells.length ? W.whereHint : undefined}>
          <span className="shrink-0 text-muted-foreground tabular-nums" aria-live="polite">
            {W.summary(n.total, n.a, n.b)}
          </span>
        </ActionHint>
        {cells.length > 0 && (
          <ActionHint hint={W.clear}>
            <Button size="icon-xs" variant="ghost" aria-label={W.clear} onClick={() => onSelection(NO_SELECTION)}>
              <X aria-hidden />
            </Button>
          </ActionHint>
        )}
      </div>
      {error && <p className="text-bad">{error.message}</p>}
      {said && <p className="text-muted-foreground">{said}</p>}
    </div>
  );
}

/** A preset of the menu: its words, then its count in both chats and in each, each a choice. */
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
      <ActionHint hint={preset.pending ? W.busyHint(preset.pending) : undefined}>
        <span className="flex-1 text-xs">
          {preset.label}
          {preset.pending > 0 && <span className="text-muted-foreground"> · {W.busy(preset.pending)}</span>}
        </span>
      </ActionHint>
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
