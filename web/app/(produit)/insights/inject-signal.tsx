"use client";

import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { FlaskConical } from "lucide-react";
import { useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ApiError } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import type { Locale } from "@/lib/i18n/locale";
import {
  ANALYZE_STEPS,
  INGEST_STEPS,
  summarize,
  useRunTrace,
  type AnalyzeStep,
  type RunSummary,
  type StepView,
  type TraceEnd,
} from "@/lib/run-trace";
import { analyzeReport, simulate, type InjectReport, type SimSignal } from "@/lib/simulate";
import { cn } from "@/lib/utils";
import { ErrorNote } from "../_components/error-note";
import { progressText, RunPanel, type RunOutcome } from "../_components/run-panel";

/** What the last analysis changed, for the theme cards: the themes it created, and the feedback that joined others. */
export type Fresh = { created: ReadonlySet<number>; joined: Readonly<Record<string, number>> };
const NOTHING_FRESH: Fresh = { created: new Set(), joined: {} };

/** The queries an analysis changes: Insights reloads them when one ends. */
function reloadInsights(queryClient: QueryClient) {
  for (const key of ["themes", "insights-summary", "triage", "features", "analysis-run"]) {
    void queryClient.invalidateQueries({ queryKey: [key] });
  }
}

/**
 * The runs Insights follows (TT.8, TS.4). The injection chain this screen starts: the simulator writes the signal,
 * then the agent's own pipeline runs as for any feedback, `/ingest/run`, then `/analysis/run` once the ingest is
 * done. Or, without an injection, the analysis running when the page opened (started from the console, or before a
 * reload). Each run is followed by its live trace; the theme cards reload when the analysis ends.
 */
export function useInsightsRuns() {
  const queryClient = useQueryClient();
  const sim = useQuery({ queryKey: ["simulate"], queryFn: simulate.status });
  const analysisStatus = useQuery({ queryKey: ["analysis-run"], queryFn: simulate.analysisStatus });
  const startedAt = useRef(0);
  const [injected, setInjected] = useState<{ report: InjectReport; seconds: number } | null>(null);
  const [ingestRunId, setIngestRunId] = useState<number | null>(null);
  const [analysisStarted, setAnalysisStarted] = useState<number | null>(null);
  const [fresh, setFresh] = useState<Fresh>(NOTHING_FRESH);

  const analysis = useMutation({
    mutationFn: simulate.runAnalysis,
    onSuccess: ({ run_id }) => setAnalysisStarted(run_id),
    onError: async (error) => {
      if (!(error instanceof ApiError && error.status === 409)) return;
      const { data } = await analysisStatus.refetch();
      if (data?.running && data.run_id !== null) setAnalysisStarted(data.run_id); // already going: follow it
    },
  });
  const ingestTrace = useRunTrace(ingestRunId, (_, end) => {
    if (end.type === "done") analysis.mutate();
  });
  const ingest = useMutation({ mutationFn: simulate.runIngest, onSuccess: ({ run_id }) => setIngestRunId(run_id) });
  const inject = useMutation({
    mutationFn: simulate.inject,
    onMutate: () => {
      startedAt.current = Date.now();
      ingest.reset(); // a refusal from the last chain is not this one's
      analysis.reset();
      setInjected(null);
      setIngestRunId(null);
      setAnalysisStarted(null);
      setFresh(NOTHING_FRESH);
    },
    onSuccess: (report) => {
      setInjected({ report, seconds: (Date.now() - startedAt.current) / 1000 });
      ingest.mutate(); // even when nothing was written: a click after a failed run finishes it
    },
  });

  const analysisRunId = analysisStarted ?? (analysisStatus.data?.running ? analysisStatus.data.run_id : null);
  const analysisTrace = useRunTrace(analysisRunId, (_, end: TraceEnd) => {
    reloadInsights(queryClient);
    const report = end.type === "done" ? analyzeReport(end.report) : null;
    if (report) setFresh({ created: new Set(report.themes), joined: report.joined });
  });

  const chained = inject.isPending || injected !== null;
  const ingestSummary = summarize(ingestTrace.events, INGEST_STEPS);
  const analysisSummary = summarize(analysisTrace.events, ANALYZE_STEPS);
  const refused = [inject, ingest, analysis].find((m) => m.isError)?.error ?? null;
  const running =
    inject.isPending ||
    ingest.isPending ||
    analysis.isPending ||
    (ingestRunId !== null && ingestSummary.end === null && !ingestTrace.lost) ||
    (analysisRunId !== null && analysisSummary.end === null && !analysisTrace.lost);

  return {
    signals: sim.data?.enabled ? sim.data.signals : [],
    start: (signal: string) => inject.mutate(signal),
    running,
    refused,
    fresh,
    chain: chained
      ? {
          injecting: inject.isPending,
          injected,
          ingest: { summary: ingestSummary, elapsed: ingestTrace.elapsed, lost: ingestTrace.lost },
        }
      : null,
    analysis:
      analysisRunId !== null
        ? { runId: analysisRunId, summary: analysisSummary, elapsed: analysisTrace.elapsed, lost: analysisTrace.lost }
        : null,
  };
}

export type InsightsRuns = ReturnType<typeof useInsightsRuns>;

// ── The button and its dialog ───────────────────────────────────────────────────────────────────────

/** « Injecter un signal », labelled « Simulation »: hidden when the simulator is off (`SIMULATE_ENABLED=false`). */
export function InjectSignal({ runs, t }: { runs: InsightsRuns; t: Dictionary }) {
  const [open, setOpen] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);
  const s = t.simulate;
  if (runs.signals.length === 0) return null;
  const signal = runs.signals.find((x) => x.id === picked) ?? runs.signals[0];

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <Button
        variant="outline"
        onClick={() => setOpen(true)}
        disabled={runs.running}
        title={runs.running ? s.busy : s.buttonHint}
        aria-haspopup="dialog"
        className="shrink-0"
      >
        <FlaskConical aria-hidden />
        {s.button}
        <SimulationLabel t={t} />
      </Button>
      <DialogContent closeLabel={s.close}>
        <DialogHeader>
          <div className="flex items-center gap-2">
            <DialogTitle>{s.title}</DialogTitle>
            <SimulationLabel t={t} />
          </div>
          <DialogDescription>{s.description}</DialogDescription>
        </DialogHeader>

        <fieldset className="flex flex-col gap-2">
          <legend className="mb-1 text-xs font-medium tracking-wide text-muted-foreground uppercase">{s.signal}</legend>
          {runs.signals.map((x) => (
            <SignalChoice key={x.id} signal={x} selected={x.id === signal.id} onSelect={() => setPicked(x.id)} t={t} />
          ))}
        </fieldset>

        <div className="flex flex-col gap-1.5">
          <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">{s.stepsTitle}</p>
          <ol className="list-decimal space-y-1 pl-5 text-sm">
            {s.steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
          <p className="text-xs text-muted-foreground">{s.idempotent}</p>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)}>
            {s.cancel}
          </Button>
          <Button
            onClick={() => {
              setOpen(false);
              runs.start(signal.id);
            }}
            disabled={runs.running}
          >
            {s.confirm}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function SimulationLabel({ t }: { t: Dictionary }) {
  return (
    <Badge variant="outline" className="border-warn-dot/50 bg-warn-subtle text-warn">
      {t.simulate.label}
    </Badge>
  );
}

function SignalChoice({
  signal,
  selected,
  onSelect,
  t,
}: {
  signal: SimSignal;
  selected: boolean;
  onSelect: () => void;
  t: Dictionary;
}) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onSelect}
      className={cn(
        "flex flex-col gap-0.5 rounded-lg border px-3 py-2 text-left",
        selected ? "border-foreground/40 bg-muted/60" : "hover:bg-muted/40",
      )}
    >
      {/* The theme the analysis should find: seed content, French in both locales. */}
      <span className="font-medium" lang="fr">
        {signal.label}
      </span>
      <span className="text-xs text-muted-foreground">{t.simulate.writes(signal.intake, signal.inapp)}</span>
      <span className="text-xs text-muted-foreground">{t.simulate.accounts(signal.accounts)}</span>
    </button>
  );
}

// ── The run panel ───────────────────────────────────────────────────────────────────────────────────

/** The injection chain, or an analysis run alone, in the shared run panel; a refused start in plain words. */
export function InsightsRunPanel({ runs, locale, t }: { runs: InsightsRuns; locale: Locale; t: Dictionary }) {
  const { chain, analysis, refused } = runs;
  const s = t.simulate;
  const a = t.analysisRun;
  const note = refused && <ErrorNote error={refused} byStatus={{ 409: s.conflict, 502: s.sourceDown, 503: s.sourceDown }} tone="warn" />;
  if (chain === null && analysis === null) return note || null;

  const analysisSummary = analysis?.summary ?? summarize([], ANALYZE_STEPS);
  const outcome = analysisOutcome(analysis?.summary ?? null, analysis?.lost ?? false, t);
  const stepName = (id: string) =>
    id === "inject" || id === "collect" ? s.stepNames[id] : (a.steps[id as AnalyzeStep] ?? id);
  const text = progressText(a, stepName, locale);

  if (chain === null && analysis !== null) {
    return (
      <>
        {note}
        <RunPanel
          title={a.title(analysis.runId)}
          summary={analysis.summary}
          elapsed={analysis.elapsed}
          text={text}
          outcome={outcome}
          technicalDetail={t.common.technicalDetail}
        />
      </>
    );
  }
  if (chain === null) return note || null;

  const injectStep: StepView = {
    id: "inject",
    state: chain.injecting ? "running" : chain.injected ? "done" : refused ? "failed" : "waiting",
    seconds: chain.injected?.seconds ?? 0,
    calls: 0,
    items: null,
  };
  const ingestEnd = chain.ingest.summary.end;
  const summary: RunSummary = {
    ...analysisSummary,
    steps: [injectStep, ...chain.ingest.summary.steps, ...analysisSummary.steps],
    end: analysisSummary.end ?? (ingestEnd?.type === "error" ? ingestEnd : null),
  };
  const chainOutcome: RunOutcome = chain.injecting
    ? { tone: "info", text: s.injecting }
    : ingestEnd?.type === "error"
      ? { tone: "bad", text: s.collectFailed }
      : analysis === null
        ? refused
          ? { tone: "warn", text: s.conflict }
          : { tone: "info", text: s.collecting }
        : outcome;
  const written = chain.injected?.report;

  return (
    <>
      {note}
      <RunPanel
        title={s.panelTitle}
        aside={
          <Badge variant="outline" className="border-warn-dot/50 bg-warn-subtle text-warn">
            {s.label}
          </Badge>
        }
        summary={summary}
        elapsed={chain.ingest.elapsed + (analysis?.elapsed ?? 0)}
        text={text}
        outcome={chainOutcome}
        technicalDetail={t.common.technicalDetail}
      >
        {written && (
          <p className="text-xs text-muted-foreground">
            {s.written(written.written.intake + written.written.inapp, written.already)}
          </p>
        )}
      </RunPanel>
    </>
  );
}

function analysisOutcome(summary: RunSummary | null, lost: boolean, t: Dictionary): RunOutcome {
  const a = t.analysisRun;
  const end = summary?.end ?? null;
  if (end?.type === "error") return { tone: "bad", text: a.failed };
  if (end?.type === "done") {
    const report = analyzeReport(end.report);
    if (report?.stopped) return { tone: "bad", text: a.stopped, detail: report.stopped };
    return { tone: "good", text: a.done(report?.extracted ?? 0, report?.themes.length ?? 0) };
  }
  if (lost) return { tone: "warn", text: a.lost };
  return { tone: "info", text: a.running };
}
