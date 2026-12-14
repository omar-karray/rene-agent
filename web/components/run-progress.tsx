"use client";

import { Check, ChevronRight, Circle, CircleDashed, LoaderCircle, X } from "lucide-react";
import { Fragment } from "react";
import { ReneMark } from "@/components/kit/rene-mark";
import { Progress } from "@/components/ui/progress";
import type { RunSummary, StepState, StepView } from "@/lib/run-trace";
import { cn } from "@/lib/utils";

/** The words around the numbers: the console passes English, the product screens their dictionary's. */
export type RunProgressText = {
  /** A step's name: the node itself in the console, the PO's words on a product screen. */
  step: (id: string) => string;
  states: Record<StepState, string>;
  /** Total model calls so far, and how many failed (network or provider error, not a retried answer). */
  calls: (count: number, failed: number) => string;
  elapsed: (seconds: number) => string;
  duration: (seconds: number) => string;
  error: string;
};

const ICONS: Record<StepState, typeof Check> = {
  waiting: Circle,
  running: LoaderCircle,
  done: Check,
  failed: X,
  skipped: CircleDashed,
};

/**
 * A run's steps in order (waiting grey, running pulsing, done ✓ with its duration, failed red), then a progress bar
 * where a total is known, the model call count, the elapsed time and the error. Presentational: the run is followed
 * by `useRunTrace` and summarised by `summarize` (lib/run-trace.ts).
 */
export function RunProgress({
  summary,
  elapsed,
  text,
  mono = false,
  agent = false,
}: {
  summary: RunSummary;
  elapsed: number;
  text: RunProgressText;
  /** Step names in a monospace font (graph node names). */
  mono?: boolean;
  /**
   * The product's look (R7 board 7): the step running is the assistant's work, its working mark and its violet (no
   * spinner, no pulse), the bar violet. The console keeps the neutral run look.
   */
  agent?: boolean;
}) {
  const { progress, end } = summary;
  return (
    <div className="flex flex-col gap-3">
      <ol className="flex flex-wrap items-center gap-x-1 gap-y-2 text-sm">
        {summary.steps.map((step, index) => (
          <Fragment key={step.id}>
            {index > 0 && <ChevronRight aria-hidden className="size-3.5 shrink-0 text-muted-foreground/60" />}
            <Step step={step} text={text} mono={mono} agent={agent} />
          </Fragment>
        ))}
      </ol>
      {progress && progress.total > 0 && (
        <Progress
          value={(100 * progress.done) / progress.total}
          aria-label={`${progress.done}/${progress.total}`}
          className={cn(agent && "[&_[data-slot=progress-indicator]]:bg-ai")}
        />
      )}
      <p className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted-foreground tabular-nums">
        {(summary.calls > 0 || summary.failedCalls > 0) && <span>{text.calls(summary.calls, summary.failedCalls)}</span>}
        <span>{text.elapsed(elapsed)}</span>
      </p>
      {end?.type === "error" && (
        <p role="alert" className="text-sm text-bad">
          {text.error} <span className="font-mono text-xs">{end.detail}</span>
        </p>
      )}
    </div>
  );
}

function Step({ step, text, mono, agent }: { step: StepView; text: RunProgressText; mono: boolean; agent: boolean }) {
  const Icon = ICONS[step.state];
  const working = agent && step.state === "running";
  const detail =
    step.state === "running" && step.items
      ? `${step.items.done}/${step.items.total}`
      : step.state === "done" || step.state === "failed"
        ? text.duration(step.seconds)
        : null;
  return (
    <li
      title={text.states[step.state]}
      className={cn(
        "flex items-center gap-1.5 rounded-md border px-2 py-1",
        step.state === "waiting" && "border-dashed text-muted-foreground",
        step.state === "skipped" && "border-dashed text-muted-foreground/70",
        step.state === "running" && !agent && "animate-pulse border-info-dot/50 bg-info-subtle text-info",
        working && "border-ai/30 bg-ai-muted text-ai",
        step.state === "done" && "bg-background",
        step.state === "failed" && "border-bad-dot/50 bg-bad-subtle text-bad",
      )}
    >
      {working ? (
        <ReneMark size={14} motion="working" label={text.states[step.state]} />
      ) : (
        <Icon
          aria-label={text.states[step.state]}
          className={cn(
            "size-3.5 shrink-0",
            step.state === "running" && "animate-spin",
            step.state === "done" && "text-ok",
          )}
        />
      )}
      <span className={cn(mono && "font-mono text-xs")}>{text.step(step.id)}</span>
      {detail && <span className="text-xs text-muted-foreground tabular-nums">{detail}</span>}
    </li>
  );
}
