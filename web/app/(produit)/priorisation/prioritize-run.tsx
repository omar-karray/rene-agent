"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CircleAlert, CircleCheck } from "lucide-react";
import { ReneMark } from "@/components/kit/rene-mark";
import { ObjectKey } from "@/components/object-key";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { ApiError, api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDateTime, formatDayMonth, type Locale } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { PLAN_STEPS, runReport, type PlanRunReport, type PlanStep, type PlanView } from "@/lib/plan";
import { summarize, useRunTrace, type RunSummary } from "@/lib/run-trace";
import { cn } from "@/lib/utils";
import { AiChip } from "../_components/ai";
import { progressText, RunPanel, type RunOutcome } from "../_components/run-panel";
import { limitLine } from "../_components/chat/limit-notice";

/** Why a re-run was refused (409), told apart by `GET /prioritize/run`: its own run is going on, or an analysis. */
export type Conflict = "prioritize" | "analysis" | null;

/** How long « Classement mis à jour » stays in the toolbar once a run ends well (the chat keeps its notice). */
export const DONE_SHOWN_MS = 8_000;

/**
 * The prioritize run this screen follows: the one it started, or, on load, the one the API says is running (a page
 * reloaded mid-run, a run started from the console, or one chained after an analysis). The plan is reloaded when the
 * run ends, whatever the outcome; `fresh` holds for `DONE_SHOWN_MS` after the end.
 */
export function usePrioritizeRun() {
  const queryClient = useQueryClient();
  const status = useQuery({ queryKey: ["prioritize-run"], queryFn: api.prioritizeStatus });
  const [started, setStarted] = useState<number | null>(null);
  const [conflict, setConflict] = useState<Conflict>(null);
  const [fresh, setFresh] = useState(false);
  const runId = started ?? (status.data?.running ? status.data.run_id : null);

  const trace = useRunTrace(runId, (ended) => {
    setStarted(ended); // keep showing the outcome after the status says nothing runs any more
    setFresh(true);
    void queryClient.invalidateQueries({ queryKey: ["plan"] });
    void queryClient.invalidateQueries({ queryKey: ["request"] });
  });
  useEffect(() => {
    if (!fresh) return;
    const timer = setTimeout(() => setFresh(false), DONE_SHOWN_MS);
    return () => clearTimeout(timer);
  }, [fresh]);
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
  return { runId, summary, elapsed: trace.elapsed, lost: trace.lost, running, fresh, start, conflict };
}

export type PrioritizeRun = ReturnType<typeof usePrioritizeRun>;

/** Where the run stands, for the toolbar: running, just done, failed, or at rest on the plan's last run. */
export type RunState = "running" | "done" | "failed" | "idle";

export function runState(run: Pick<PrioritizeRun, "runId" | "summary" | "running" | "fresh">): RunState {
  if (run.running) return "running";
  if (run.runId === null) return "idle";
  if (run.summary.end?.type === "error") return "failed";
  return run.fresh && run.summary.end?.type === "done" ? "done" : "idle";
}

/**
 * The toolbar's run status (rev 2 « Tableau », the library's Run status), four states:
 * - at rest: René's chip with the plan's run, its day, and « 13 à revoir » (a click shows only those rows);
 * - running: the step in the PO's words, how many requests of how many, the time, « Détails »;
 * - done, for 8 s: « Classement mis à jour » with the new run, « Détails » (the plan reloads; the chat has its notice);
 * - failed: « Échec : le plan d'avant reste en place », « Détails ».
 * « Détails » opens the run's steps (today's RunPanel) in a popover.
 */
export function RunStatus({
  plan,
  run,
  staleOnly,
  onStaleOnly,
  locale,
  t,
}: {
  plan: PlanView | undefined;
  run: PrioritizeRun;
  staleOnly: boolean;
  onStaleOnly: (on: boolean) => void;
  locale: Locale;
  t: Dictionary;
}) {
  const r = t.plan.runStatus;
  const state = runState(run);
  const details =
    run.runId !== null ? (
      <RunDetails runId={run.runId} summary={run.summary} elapsed={run.elapsed} lost={run.lost} locale={locale} t={t} />
    ) : null;
  const line = "flex min-w-0 items-center gap-2 text-sm";

  if (state === "running") {
    const step = run.summary.steps.find((s) => s.state === "running");
    const progress = run.summary.progress;
    return (
      <span role="status" className={line}>
        {/* René's mark, working: the run's only motion (R7 board 6a), the step in his violet; code's numbers neutral. */}
        <ReneMark size={14} motion="working" />
        <span className="truncate font-medium text-ai">{step ? t.plan.progress.steps[step.id as PlanStep] : t.plan.progress.running}</span>
        {progress && (
          <span className="font-mono text-xs text-muted-foreground tabular-nums">{r.progress(progress.done, progress.total)}</span>
        )}
        <span className="font-mono text-xs text-muted-foreground tabular-nums">{clock(run.elapsed)}</span>
        {details}
      </span>
    );
  }
  if (state === "done") {
    return (
      <span role="status" className={line}>
        <CircleCheck className="size-4 shrink-0 text-ok" aria-hidden />
        <span className="font-medium">{r.done}</span>
        {run.runId !== null && <ObjectKey type="run" id={run.runId} className="text-xs" />}
        {details}
      </span>
    );
  }
  if (state === "failed") {
    return (
      <span role="status" className={line}>
        <CircleAlert className="size-4 shrink-0 text-bad" aria-hidden />
        <span className="truncate font-medium text-bad">{r.failed}</span>
        {details}
      </span>
    );
  }
  if (!plan) return null; // loading, or not answering: the frame says it
  if (!plan.run) return <span className="text-sm text-muted-foreground">{r.none}</span>;
  const by = { provider: plan.run.provider, model: plan.run.model, run_id: plan.run.run_id, at: plan.run.judged_at, prompts: [] };
  return (
    <span className={line}>
      <AiChip by={by} showRun />
      <span
        className="text-xs whitespace-nowrap text-muted-foreground"
        title={t.plan.judged(formatKey("run", plan.run.run_id), formatDateTime(plan.run.judged_at, locale) ?? "")}
      >
        {formatDayMonth(plan.run.judged_at, locale)}
      </span>
      {plan.stale_judgments > 0 && (
        <button
          type="button"
          aria-pressed={staleOnly}
          onClick={() => onStaleOnly(!staleOnly)}
          title={`${t.plan.staleJudgments(plan.stale_judgments)}. ${staleOnly ? t.plan.staleClear : t.plan.staleFilter}`}
          className={cn(
            "inline-flex h-5 shrink-0 items-center rounded border border-warn-dot/50 bg-warn-subtle px-1.5 text-xs font-medium whitespace-nowrap text-warn outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
            staleOnly && "ring-1 ring-warn-dot",
          )}
        >
          {t.plan.staleShort(plan.stale_judgments)}
        </button>
      )}
    </span>
  );
}

/** « 1:20 »: the run's time on the toolbar, minutes and seconds. */
function clock(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

/** How a prioritization run went, in the PO's words; a stop on the provider's limit says until when (rev 3). */
function planOutcome(
  summary: RunSummary,
  report: PlanRunReport | null,
  lost: boolean,
  locale: Locale,
  t: Dictionary,
): RunOutcome {
  const p = t.plan.progress;
  const counts = report ? p.report(report.judged, report.reused, report.failed) : "";
  if (summary.end?.type === "error") return { tone: "bad", text: p.failed };
  if (report?.stopped) {
    const said = report.stopped_limit ? p.stoppedLimit(limitLine(report.stopped_limit, locale, t)) : p.stopped;
    return { tone: "warn", text: `${said} ${counts}`.trim(), detail: report.stopped };
  }
  if (summary.end?.type === "done") return { tone: "good", text: `${p.done} ${counts}`.trim() };
  return lost ? { tone: "warn", text: p.lost } : { tone: "info", text: p.running };
}

/** « Détails »: the run's steps in the PO's words, then how it ended, with what it judged and reused. */
function RunDetails({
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
  const outcome = planOutcome(summary, report, lost, locale, t);
  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          type="button"
          className="shrink-0 rounded text-xs text-muted-foreground outline-none hover:text-foreground hover:underline focus-visible:ring-2 focus-visible:ring-ring/50"
        >
          {t.plan.runStatus.details}
        </button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-[26rem] border-0 bg-transparent p-0 shadow-lg">
        <RunPanel
          title={p.title(runId)}
          summary={summary}
          elapsed={elapsed}
          text={progressText(p, (id) => p.steps[id as PlanStep] ?? id, locale)}
          outcome={outcome}
          technicalDetail={t.common.technicalDetail}
        />
      </PopoverContent>
    </Popover>
  );
}
