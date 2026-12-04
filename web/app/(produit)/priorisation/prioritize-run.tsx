"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import type { Locale } from "@/lib/i18n/locale";
import { PRIORITIZE_STEPS, type PrioritizeStep } from "@/lib/product";
import { summarize, useRunTrace, type RunSummary } from "@/lib/run-trace";
import { progressText, RunPanel, type RunOutcome } from "../_components/run-panel";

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

/** The run's progress in the PO's words, then how it ended (the shared run panel, TT.8). */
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
  const stopped = stoppedReason(summary);
  const outcome: RunOutcome =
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
    <RunPanel
      title={p.title(runId)}
      summary={summary}
      elapsed={elapsed}
      text={progressText(p, (id) => p.steps[id as PrioritizeStep] ?? id, locale)}
      outcome={outcome}
      technicalDetail={t.common.technicalDetail}
    />
  );
}
