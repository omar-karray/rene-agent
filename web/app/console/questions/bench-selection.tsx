"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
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
  SELECTION_SLOTS,
  keysOf,
  orderedCells,
  presetCells,
  presetCount,
  skippedLine,
  summary,
  syntaxOf,
  type PresetView,
  type RelaunchOptions,
  type SelectionSlot,
} from "@/lib/bench-selection";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "../_components/can-act";
import { benchApi, type ModelChoice, type Slot } from "./bench-api";
import type { AskMode } from "./bench-layout";

/*
 * Relaunch any selection (TC.34 part 2): one calm bar above the questions. The PO ticks cells (a checkbox per
 * question and chat, on each question's line), or fills them from « Select » (each preset with its counts, per chat
 * or both, read by the API from code's score: not answered, fail, partial, not pass, not asked, all), or types the
 * API's short syntax in the field (`q01:a q05 q07-q09`, `fail:a`; Enter resolves it, the API says why when it names
 * nothing). The bar says « 5 turns: 2 in René A, 3 in René B »; « Relaunch » asks them on the chats' models, with its
 * options: as a launch asks (alone, or the next turn of each chat's conversation) or each after the questions it
 * follows in a new conversation; this session or a new one; the questions that write only on the opt-in. Cells queued
 * or running, a chat with no model, a question that writes without the opt-in: skipped, said with why.
 */

/** The bar's state, held by the workbench: the cells ticked (keys « q05:b ») and the field's words. */
export type BenchSelection = { cells: ReadonlySet<string>; text: string };
export const NO_SELECTION: BenchSelection = { cells: new Set(), text: "" };

export function SelectionBar({
  sessionId,
  questionIds,
  version,
  selection,
  onSelection,
  chats,
  mode,
  writes,
  label,
  onSession,
}: {
  sessionId: number;
  questionIds: string[];
  /** Moves when an answer of the session moves: the presets are read again. */
  version: string;
  selection: BenchSelection;
  onSelection: (next: BenchSelection) => void;
  /** The chats switched on, each with its model: the relaunch asks on them. */
  chats: Partial<Record<Slot, ModelChoice>>;
  mode: AskMode;
  /** The set's questions that write: the opt-in shows only when there are some. */
  writes: number;
  /** A new session's label: what the chats compare. */
  label: string | null;
  /** A relaunch into a new session: the workbench opens it. */
  onSession: (id: number) => void;
}) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const [options, setOptions] = useState<RelaunchOptions>(DEFAULT_RELAUNCH);
  const presets = useQuery({
    queryKey: ["bench", "selection", sessionId, version],
    queryFn: () => benchApi.selection(sessionId),
    placeholderData: (previous) => previous,
  });
  const typed = useMutation({
    mutationFn: (only: string) => benchApi.selection(sessionId, only),
    onSuccess: (found, only) => onSelection({ cells: keysOf(found.resolved?.cells ?? []), text: only }),
  });
  const cells = orderedCells(selection.cells, questionIds);
  const relaunch = useMutation({
    mutationFn: () =>
      benchApi.relaunch(sessionId, {
        only: syntaxOf(cells),
        chats,
        mode,
        replay: options.replay,
        new_session: options.newSession,
        label: options.newSession ? label : null,
        writes: options.writes,
      }),
    onSuccess: (made) => {
      onSelection({ cells: new Set(), text: "" });
      void queryClient.invalidateQueries({ queryKey: ["bench", "session", made.session.id] });
      void queryClient.invalidateQueries({ queryKey: ["bench", "sessions"] });
      if (made.session.id !== sessionId) onSession(made.session.id);
    },
  });
  const pick = (preset: PresetView, slot: SelectionSlot | null) => {
    typed.reset();
    onSelection({ cells: keysOf(presetCells(preset, slot)), text: slot ? `${preset.name}:${slot}` : preset.name });
  };
  const noChat = Object.keys(chats).length === 0;
  const done = relaunch.data;
  const said = typed.data?.resolved?.skipped.length ? skippedLine(typed.data.resolved.skipped) : null;
  const error = typed.error ?? relaunch.error ?? presets.error;
  return (
    <div className="space-y-1 border-t px-4 py-1.5 text-xs" aria-label="Selection">
      <div className="flex min-h-7 flex-wrap items-center gap-x-2 gap-y-1">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button size="xs" variant="outline" disabled={!presets.data}>
              <ListFilter aria-hidden /> Select <ChevronDown aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start" className="min-w-72">
            <DropdownMenuLabel className="text-[11px] font-normal text-muted-foreground">
              By code&apos;s score of the latest answers: both chats, or one
            </DropdownMenuLabel>
            {presets.data?.presets.map((p) => (
              <PresetRow key={p.name} preset={p} onPick={pick} />
            ))}
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={() => onSelection({ cells: new Set(), text: "" })}>Clear the selection</DropdownMenuItem>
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
            placeholder="q01:a q05 q07-q09 · fail:a · Enter"
            aria-label="Selection: presets or questions, Enter to apply"
            aria-invalid={typed.isError}
            title="A preset (not_answered, fail, partial, not_pass, not_asked, all) or questions (q05, q07-q09), each with :a or :b for one chat; Enter applies it"
            className="h-6 w-full rounded border bg-background px-1.5 font-mono text-[11px] outline-none focus-visible:ring-2 focus-visible:ring-ring/50 aria-invalid:border-bad"
          />
        </form>
        <span className="shrink-0 text-muted-foreground tabular-nums" aria-live="polite">
          {summary(cells)}
        </span>
        {cells.length > 0 && (
          <Button size="icon-xs" variant="ghost" aria-label="Clear the selection" title="Clear the selection" onClick={() => onSelection({ cells: new Set(), text: "" })}>
            <X aria-hidden />
          </Button>
        )}
        <RelaunchOptionsButton value={options} onChange={setOptions} mode={mode} writes={writes} />
        <Button
          size="xs"
          variant="outline"
          disabled={cells.length === 0 || noChat || relaunch.isPending || !canAct}
          className={cn(!canAct && READ_ONLY_HOVER)}
          title={actionTitle(
            canAct,
            noChat
              ? "Choose a model for René A or René B first"
              : cells.length === 0
                ? "Tick questions, pick from « Select », or type them"
                : `${summary(cells)}, on the chats' models`,
          )}
          onClick={() => relaunch.mutate()}
        >
          <RotateCw aria-hidden /> Relaunch
        </Button>
      </div>
      {error && <p className="text-bad">{error.message}</p>}
      {said && <p className="text-muted-foreground">{said}</p>}
      {done && (
        <p className="text-muted-foreground">
          Queued {done.queued} {done.queued === 1 ? "turn" : "turns"}
          {done.followed.length > 0 && ` (${done.followed.length} it follows first)`}
          {done.session.id !== sessionId && ` in session #${done.session.id}`}
          {skippedLine(done.skipped) && ` · ${skippedLine(done.skipped)}`}
        </p>
      )}
    </div>
  );
}

/** A preset of the menu: its words, then its count in both chats, in René A, in René B, each a choice. */
function PresetRow({ preset, onPick }: { preset: PresetView; onPick: (p: PresetView, slot: SelectionSlot | null) => void }) {
  const choices: (SelectionSlot | null)[] = [null, ...SELECTION_SLOTS];
  return (
    <div className="flex items-center gap-1 px-2 py-0.5">
      <span className="flex-1 text-xs" title={preset.pending ? `${preset.pending} more queued or running: skipped` : undefined}>
        {preset.label}
        {preset.pending > 0 && <span className="text-muted-foreground"> · {preset.pending} busy</span>}
      </span>
      {choices.map((slot) => {
        const n = presetCount(preset, slot);
        return (
          <DropdownMenuItem
            key={slot ?? "both"}
            disabled={n === 0}
            onSelect={() => onPick(preset, slot)}
            className="justify-end px-1.5 py-0.5 font-mono text-[11px] tabular-nums"
            aria-label={`${preset.label}, ${slot ? `René ${slot.toUpperCase()}` : "both chats"}: ${n}`}
          >
            <span className="text-muted-foreground">{slot ? slot.toUpperCase() : "both"}</span> {n}
          </DropdownMenuItem>
        );
      })}
    </div>
  );
}

function RelaunchOptionsButton({
  value,
  onChange,
  mode,
  writes,
}: {
  value: RelaunchOptions;
  onChange: (next: RelaunchOptions) => void;
  mode: AskMode;
  writes: number;
}) {
  const changed = value.replay || value.newSession || value.writes;
  const radio = "mt-0.5 accent-foreground";
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button size="icon-xs" variant={changed ? "secondary" : "ghost"} aria-label="Relaunch options" title="Relaunch options: how, where, writes">
          <SlidersHorizontal aria-hidden />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80 space-y-2 text-xs">
        <fieldset className="space-y-1">
          <legend className="font-medium">Ask each turn</legend>
          <label className="flex items-start gap-2">
            <input type="radio" name="relaunch-how" className={radio} checked={!value.replay} onChange={() => onChange({ ...value, replay: false })} />
            <span>{mode === "conversation" ? "as the next turn of each chat's conversation" : "alone, in a fresh thread"} (the conversation switch)</span>
          </label>
          <label className="flex items-start gap-2">
            <input type="radio" name="relaunch-how" className={radio} checked={value.replay} onChange={() => onChange({ ...value, replay: true })} />
            <span>with the turns it follows, in a new conversation</span>
          </label>
        </fieldset>
        <fieldset className="space-y-1">
          <legend className="font-medium">In</legend>
          <label className="flex items-start gap-2">
            <input type="radio" name="relaunch-where" className={radio} checked={!value.newSession} onChange={() => onChange({ ...value, newSession: false })} />
            <span>this session: a new attempt beside the earlier ones</span>
          </label>
          <label className="flex items-start gap-2">
            <input type="radio" name="relaunch-where" className={radio} checked={value.newSession} onChange={() => onChange({ ...value, newSession: true })} />
            <span>a new session on this set (this one stays as it is)</span>
          </label>
        </fieldset>
        {writes > 0 && (
          <label className="flex items-start gap-2">
            <input type="checkbox" className={radio} checked={value.writes} onChange={(e) => onChange({ ...value, writes: e.target.checked })} />
            <span>
              Ask the questions that write (proposals, drafts): only with <code className="font-mono">ASSISTANT_WRITES</code> on. Off, they are skipped.
            </span>
          </label>
        )}
      </PopoverContent>
    </Popover>
  );
}
