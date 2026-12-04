"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { RunProgress, type RunProgressText } from "@/components/run-progress";
import { ApiError, api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDuration, type Locale } from "@/lib/i18n/locale";
import { PRIORITIZE_STEPS, type PrioritizeStep } from "@/lib/product";
import { summarize, useRunTrace, type RunSummary } from "@/lib/run-trace";
import { cn } from "@/lib/utils";

/** Why a re-run was refused (409), told apart by `GET /prioritize/run`: its own run is going on, or an analysis. */
export type Conflict = "prioritize" | "analysis" | null;

/**
 * The prioritize run this screen follows: the one it started, or, on load, the one the API says is running (a page
 * reloaded mid-run, or a run started from the console). The ranking is reloaded when the run ends, whatever the
 * outcome; a failed run ends its trace too, so nothing waits on it.
 */
export function usePrioritizeRun() {
  const queryClient = useQueryClient();
  const status = useQuery({ queryKey: ["prioritize-run"], queryFn: api.prioritizeStatus });
  const [started, setStarted] = useState<number | null>(null);
  const [conflict, setConflict] = useState<Conflict>(null);
  const runId = started ?? (status.data?.running ? status.data.run_id : null);

  const trace = useRunTrace(runId, (ended) => {
    setStarted(ended); // keep showing the outcome after the status says nothing runs any more
    void queryClient.invalidateQueries({ queryKey: ["ranking"] });
  });
  const start = useMutation({
    mutationFn: api.runPrioritize,
    onMutate: () => setConflict(null),
    onSuccess: ({ run_id }) => setStarted(run_id),
    onError: async (error) => {
      if (!(error instanceof ApiError && error.status === 409)) return;
      const { data } = await status.refetch();
      if (data?.running && data.run_id !== null) {
        setStarted(data.run_id); // already going: follow it instead
        setConflict("prioritize");
      } else {
        setConflict("analysis");
      }
    },
  });

  const summary = summarize(trace.events, PRIORITIZE_STEPS);
  const running = runId !== null && summary.end === null && !trace.lost;
  return { runId, summary, elapsed: trace.elapsed, lost: trace.lost, running, start, conflict };
}

/** The prioritize report's `stopped`: the provider stopped answering, the run ended early and saved nothing. */
function stoppedReason(summary: RunSummary): string | null {
  const stopped = summary.end?.type === "done" ? summary.end.report.stopped : null;
  return typeof stopped === "string" ? stopped : null;
}

/** The run's progress in the PO's words, then how it ended. */
export function PrioritizeProgress({
  runId,
  summary,
  elapsed,
  lost,
  locale,
  t,
}: {
  runId: number;
  summary: RunSummary;
  elapsed: number;
  lost: boolean;
  locale: Locale;
  t: Dictionary;
}) {
  const p = t.ranking.progress;
  const text: RunProgressText = {
    step: (id) => p.steps[id as PrioritizeStep] ?? id,
    states: p.states,
    calls: p.calls,
    elapsed: (seconds) => p.elapsed(formatDuration(seconds, locale)),
    duration: (seconds) => formatDuration(seconds, locale),
    error: p.error,
  };
  const stopped = stoppedReason(summary);
  const outcome =
    summary.end?.type === "error"
      ? { tone: "bad", text: p.failed }
      : stopped
        ? { tone: "bad", text: p.stopped, detail: stopped }
        : summary.end?.type === "done"
          ? { tone: "good", text: p.done }
          : lost
            ? { tone: "warn", text: p.lost }
            : { tone: "info", text: p.running };

  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-background p-4" aria-live="polite">
      <h2 className="text-sm font-medium">{p.title(runId)}</h2>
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
            {t.common.technicalDetail} {outcome.detail}
          </p>
        )}
      </div>
    </section>
  );
}
