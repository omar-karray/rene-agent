"use client";

import { SlidersHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { BENCH } from "../dictionary";

const W = BENCH.workbench.launchOptions;

/*
 * Launch control (TC.32, ADR-094): « Launch all » may ask the set's first questions only, run several passes (new
 * sessions on the same model, to read the spread of its answers) and, opted in, the questions that write (only while
 * the target may write).
 */

export type LaunchOptions = { limit: number | null; repeat: number; writes: boolean };
export const DEFAULT_LAUNCH: LaunchOptions = { limit: null, repeat: 1, writes: false };
const MAX_REPEAT = 10; // api/app/bench/routes/asking.py

const FIELD = "h-7 w-16 rounded-md border bg-background px-2 text-xs tabular-nums outline-none focus-visible:ring-2 focus-visible:ring-ring/50";

export function LaunchOptionsButton({
  value,
  onChange,
  questions,
  writes,
}: {
  value: LaunchOptions;
  onChange: (next: LaunchOptions) => void;
  questions: number;
  /** The set's questions that write: the opt-in shows only when there are some. */
  writes: number;
}) {
  const changed = value.limit !== null || value.repeat > 1 || value.writes;
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button size="icon-sm" variant={changed ? "secondary" : "ghost"} aria-label={W.label} title={W.title}>
          <SlidersHorizontal aria-hidden />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="space-y-2">
        <label className="flex items-center justify-between gap-2">
          <span>{W.limit}</span>
          <input
            type="number"
            min={1}
            max={questions || undefined}
            placeholder={W.all}
            className={FIELD}
            value={value.limit ?? ""}
            onChange={(e) => onChange({ ...value, limit: e.target.value ? Math.max(1, Number(e.target.value)) : null })}
          />
        </label>
        <label className="flex items-center justify-between gap-2">
          <span>{W.repeat}</span>
          <input
            type="number"
            min={1}
            max={MAX_REPEAT}
            className={FIELD}
            value={value.repeat}
            onChange={(e) => onChange({ ...value, repeat: Math.min(MAX_REPEAT, Math.max(1, Number(e.target.value) || 1)) })}
          />
        </label>
        {writes > 0 && (
          <label className="flex items-start gap-2">
            <input type="checkbox" className="mt-0.5 accent-foreground" checked={value.writes} onChange={(e) => onChange({ ...value, writes: e.target.checked })} />
            <span>{W.writes(writes)}</span>
          </label>
        )}
        <p className="text-muted-foreground">{W.passes}</p>
      </PopoverContent>
    </Popover>
  );
}
