"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import type { Locale } from "@/lib/i18n/locale";
import { PLAN_STEPS, runReport, type PlanStep } from "@/lib/plan";
import { summarize, useRunTrace, type RunSummary } from "@/lib/run-trace";
import { progressText, RunPanel, type RunOutcome } from "../_components/run-panel";

/** Why a re-run was refused (409), told apart by `GET /prioritize/run`: its own run is going on, or an analysis. */
export type Conflict = "prioritize" | "analysis" | null;

/**
 * The prioritize run this screen follows: the one it started, or, on load, the one the API says is running (a page
 * reloaded mid-run, a run started from the console, or one chained after an analysis). The plan is reloaded when the
 * run ends, whatever the outcome.
 */
export function usePrioritizeRun() {
  const queryClient = useQueryClient();
  const status = useQuery({ queryKey: ["prioritize-run"], queryFn: api.prioritizeStatus });
  const [started, setStarted] = useState<number | null>(null);
  const [conflict, setConflict] = useState<Conflict>(null);
  const runId = started ?? (status.data?.running ? status.data.run_id : null);

  const trace = useRunTrace(runId, (ended) => {
    setStarted(ended); // keep showing the outcome after the status says nothing runs any more
    void queryClient.invalidateQueries({ queryKey: ["plan"] });
    void queryClient.invalidateQueries({ queryKey: ["request"] });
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

  const summary = summarize(trace.events, PLAN_STEPS);
  const running = runId !== null && summary.end === null && !trace.lost;
  return { runId, summary, elapsed: trace.elapsed, lost: trace.lost, running, start, conflict };
}

/** The run's progress in the PO's words, then how it ended, with what it judged and reused (`views.RunSummary`). */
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
  const p = t.plan.progress;
  const report = summary.end?.type === "done" ? runReport(summary.end.report) : null;
  const counts = report ? p.report(report.judged, report.reused, report.failed) : undefined;
  const outcome: RunOutcome =
    summary.end?.type === "error"
      ? { tone: "bad", text: p.failed }
      : report?.stopped
        ? { tone: "warn", text: `${p.stopped} ${counts ?? ""}`.trim(), detail: report.stopped }
        : summary.end?.type === "done"
          ? { tone: "good", text: `${p.done} ${counts ?? ""}`.trim() }
          : lost
            ? { tone: "warn", text: p.lost }
            : { tone: "info", text: p.running };

  return (
    <RunPanel
      title={p.title(runId)}
      summary={summary}
      elapsed={elapsed}
      text={progressText(p, (id) => p.steps[id as PlanStep] ?? id, locale)}
      outcome={outcome}
      technicalDetail={t.common.technicalDetail}
    />
  );
}
