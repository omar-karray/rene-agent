"use client";

import { useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { analysisRuns, analyzeReport } from "@/lib/analysis-run";
import type { Dictionary } from "@/lib/i18n/fr";
import type { Locale } from "@/lib/i18n/locale";
import {
  ANALYZE_STEPS,
  summarize,
  useRunTrace,
  type AnalyzeStep,
  type RunSummary,
  type TraceEnd,
} from "@/lib/run-trace";
import { progressText, RunPanel, type RunOutcome } from "../_components/run-panel";
import { limitLine } from "../_components/chat/limit-notice";
import { parseLimit } from "@/lib/provider-limit";

/** What the last analysis changed, for the theme cards: the themes it created, and the feedback that joined others. */
export type Fresh = { created: ReadonlySet<number>; joined: Readonly<Record<string, number>> };
const NOTHING_FRESH: Fresh = { created: new Set(), joined: {} };

/** The queries an analysis changes: Analyse reloads them when one ends. */
function reloadThemes(queryClient: QueryClient) {
  for (const key of ["themes", "insights-summary", "triage", "requests", "analysis-run"]) {
    void queryClient.invalidateQueries({ queryKey: [key] });
  }
}

/**
 * The analysis Analyse follows (TT.8): the one running when the page opened, started from the console or before a
 * reload, followed by its live trace; the theme cards reload when it ends and mark what it changed. The page starts
 * no run itself: TU.10 took the simulator's « Injecter un signal » off its header (the API keeps `/simulate`).
 */
export function useAnalysisRun() {
  const queryClient = useQueryClient();
  const status = useQuery({ queryKey: ["analysis-run"], queryFn: analysisRuns.status });
  const [fresh, setFresh] = useState<Fresh>(NOTHING_FRESH);
  const runId = status.data?.running ? status.data.run_id : null;
  const trace = useRunTrace(runId, (_, end: TraceEnd) => {
    reloadThemes(queryClient);
    const report = end.type === "done" ? analyzeReport(end.report) : null;
    if (report) setFresh({ created: new Set(report.themes), joined: report.joined });
  });
  const summary = summarize(trace.events, ANALYZE_STEPS);
  return {
    fresh,
    run: runId !== null ? { runId, summary, elapsed: trace.elapsed, lost: trace.lost } : null,
  };
}

export type AnalysisRun = ReturnType<typeof useAnalysisRun>;

/** The running analysis in the shared run panel; nothing when none runs. */
export function AnalysisRunPanel({ analysis, locale, t }: { analysis: AnalysisRun; locale: Locale; t: Dictionary }) {
  const { run } = analysis;
  if (run === null) return null;
  const a = t.analysisRun;
  const stepName = (id: string) => a.steps[id as AnalyzeStep] ?? id;
  return (
    <RunPanel
      title={a.title(run.runId)}
      summary={run.summary}
      elapsed={run.elapsed}
      text={progressText(a, stepName, locale)}
      outcome={analysisOutcome(run.summary, run.lost, t, locale)}
      technicalDetail={t.common.technicalDetail}
    />
  );
}

/** How an analysis run is going, in the PO's words (Analyse's panel, Flux's « Recevoir un retour client »). */
export function analysisOutcome(summary: RunSummary, lost: boolean, t: Dictionary, locale: Locale): RunOutcome {
  const a = t.analysisRun;
  const end = summary.end;
  if (end?.type === "error") return { tone: "bad", text: a.failed };
  if (end?.type === "done") {
    const report = analyzeReport(end.report);
    const limit = parseLimit(report?.stopped_limit); // the provider's limit (rev 3): said calmly, with until when
    if (report?.stopped && limit) return { tone: "warn", text: a.stoppedLimit(limitLine(limit, locale, t)), detail: report.stopped };
    if (report?.stopped) return { tone: "bad", text: a.stopped, detail: report.stopped };
    return { tone: "good", text: a.done(report?.extracted ?? 0, report?.themes.length ?? 0) };
  }
  if (lost) return { tone: "warn", text: a.lost };
  return { tone: "info", text: a.running };
}
