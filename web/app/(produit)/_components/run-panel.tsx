"use client";

import type { ReactNode } from "react";
import { RunProgress, type RunProgressText } from "@/components/run-progress";
import { formatDuration, type Locale } from "@/lib/i18n/locale";
import type { RunSummary, StepState } from "@/lib/run-trace";
import { cn } from "@/lib/utils";

/** How a run is going, in one sentence: blue while it runs, green done, amber lost, red failed. */
export type RunOutcome = { tone: "info" | "good" | "warn" | "bad"; text: string; detail?: string };

/** The words around a run's numbers, as each screen's dictionary section holds them (`ranking.progress`,
 * `analysisRun`). */
export type RunWords = {
  states: Record<StepState, string>;
  calls: (count: number, failed: number) => string;
  elapsed: (duration: string) => string;
  error: string;
};

/** `RunProgress`'s text from a dictionary section and the step names of the run's graph. */
export function progressText(words: RunWords, step: (id: string) => string, locale: Locale): RunProgressText {
  return {
    step,
    states: words.states,
    calls: words.calls,
    elapsed: (seconds) => words.elapsed(formatDuration(seconds, locale)),
    duration: (seconds) => formatDuration(seconds, locale),
    error: words.error,
  };
}

/**
 * A graph run followed live on a product screen (TT.8): its title, its steps with the model calls and the elapsed
 * time (`RunProgress`), then how it ended in the PO's words. Priorisation shows its prioritize runs in it, Insights
 * its analysis runs and the injection chain. Presentational: the screen follows the run (`useRunTrace`).
 */
export function RunPanel({
  title,
  aside,
  summary,
  elapsed,
  text,
  outcome,
  technicalDetail,
  children,
}: {
  title: string;
  /** Next to the title: a « Simulation » label. */
  aside?: ReactNode;
  summary: RunSummary;
  elapsed: number;
  text: RunProgressText;
  outcome: RunOutcome;
  /** « Technical detail: », before an outcome's English detail. */
  technicalDetail: string;
  /** Under the outcome: what the run changed (a link to the new theme). */
  children?: ReactNode;
}) {
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-background p-4" aria-live="polite">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-sm font-medium">{title}</h2>
        {aside}
      </div>
      <RunProgress summary={summary} elapsed={elapsed} text={text} />
      <div
        className={cn(
          "rounded-md border px-3 py-2 text-sm",
          outcome.tone === "info" && "border-sky-200 bg-sky-50 text-sky-900",
          outcome.tone === "good" && "border-emerald-200 bg-emerald-50 text-emerald-900",
          outcome.tone === "warn" && "border-amber-200 bg-amber-50 text-amber-900",
          outcome.tone === "bad" && "border-red-200 bg-red-50 text-red-900",
        )}
      >
        <p>{outcome.text}</p>
        {outcome.detail && (
          <p className="mt-0.5 text-xs opacity-75" lang="en">
            {technicalDetail} {outcome.detail}
          </p>
        )}
      </div>
      {children}
    </section>
  );
}
