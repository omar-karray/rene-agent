"use client";

import { SlidersHorizontal } from "lucide-react";
import { useId } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { MAX_REPEAT, optionsChanged, type RunOptions } from "@/lib/bench-sessions";
import { BENCH } from "../dictionary";
import { ActionHint } from "../action-hint";

const W = BENCH.workbench.runOptions;

/*
 * One session's run options (TC.32, TC.34, ADR-094), beside its run controls in the Sessions card: « Launch all » may
 * ask the set's first questions only and run several passes (new sessions on the same model, to read the spread of its
 * answers); « Relaunch » asks the ticked questions as a launch asks or each with the turns it follows in a new
 * conversation (a conversation session only), in this session or a new one; both ask the questions that write only on
 * the opt-in (only while the target may write). The trigger is tinted while anything is off the default.
 */

function Choice({ value, label, disabled }: { value: string; label: string; disabled?: boolean }) {
  const id = useId();
  return (
    <div className="flex items-start gap-2">
      <RadioGroupItem id={id} value={value} disabled={disabled} className="mt-0.5" />
      <label htmlFor={id} className="leading-snug data-[disabled]:text-muted-foreground" data-disabled={disabled || undefined}>
        {label}
      </label>
    </div>
  );
}

export function RunOptionsButton({
  value,
  onChange,
  name,
  questions,
  writes,
  conversation,
}: {
  value: RunOptions;
  onChange: (next: RunOptions) => void;
  /** The session's name, for the trigger's label. */
  name: string;
  questions: number;
  /** The set's questions that write: the opt-in shows only when there are some. */
  writes: number;
  /** The session runs as one conversation: a relaunch may replay the turns a question follows. */
  conversation: boolean;
}) {
  const limitId = useId();
  const repeatId = useId();
  const changed = optionsChanged(value);
  return (
    <Popover>
      <PopoverTrigger asChild>
        <ActionHint hint={changed ? W.changed : W.title}>
          <Button size="sm" variant={changed ? "secondary" : "ghost"} aria-label={W.label(name)}>
            <SlidersHorizontal aria-hidden /> {W.short}
          </Button>
        </ActionHint>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80 space-y-3 text-xs">
        <fieldset className="space-y-1.5">
          <legend className="mb-1 font-medium">{W.launchHead}</legend>
          <div className="flex items-center justify-between gap-2">
            <label htmlFor={limitId}>{W.limit}</label>
            <Input
              id={limitId}
              type="number"
              min={1}
              max={questions || undefined}
              placeholder={W.all}
              className="h-7 w-16 text-xs tabular-nums md:text-xs"
              value={value.limit ?? ""}
              onChange={(e) => onChange({ ...value, limit: e.target.value ? Math.max(1, Number(e.target.value)) : null })}
            />
          </div>
          <div className="flex items-center justify-between gap-2">
            <label htmlFor={repeatId}>{W.repeat}</label>
            <Input
              id={repeatId}
              type="number"
              min={1}
              max={MAX_REPEAT}
              className="h-7 w-16 text-xs tabular-nums md:text-xs"
              value={value.repeat}
              onChange={(e) => onChange({ ...value, repeat: Math.min(MAX_REPEAT, Math.max(1, Number(e.target.value) || 1)) })}
            />
          </div>
          <p className="text-muted-foreground">{W.passes}</p>
        </fieldset>
        <fieldset className="space-y-1.5 border-t pt-2">
          <legend className="mb-1 font-medium">{W.relaunchHead}</legend>
          <RadioGroup value={value.replay ? "replay" : "as-launched"} onValueChange={(v) => onChange({ ...value, replay: v === "replay" })} className="gap-1.5">
            <Choice value="as-launched" label={W.asLaunched} />
            <Choice value="replay" label={conversation ? W.replay : W.replayOff} disabled={!conversation} />
          </RadioGroup>
          <RadioGroup
            value={value.newSession ? "new" : "this"}
            onValueChange={(v) => onChange({ ...value, newSession: v === "new" })}
            className="gap-1.5 pt-1"
          >
            <Choice value="this" label={W.thisSession} />
            <Choice value="new" label={W.newSession} />
          </RadioGroup>
        </fieldset>
        {writes > 0 && (
          <label className="flex items-start gap-2 border-t pt-2">
            <input type="checkbox" className="mt-0.5 accent-foreground" checked={value.writes} onChange={(e) => onChange({ ...value, writes: e.target.checked })} />
            <span>{W.writes(writes)}</span>
          </label>
        )}
      </PopoverContent>
    </Popover>
  );
}
