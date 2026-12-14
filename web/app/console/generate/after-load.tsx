"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LoaderCircle, Play } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { InfoChip } from "@/components/kit/info-chip";
import { Button } from "@/components/ui/button";
import { actionTitle } from "@/lib/account";
import { ApiError } from "@/lib/api";
import { summarize, useRunTrace, type RunSummary, type RunTrace } from "@/lib/run-trace";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "../_components/can-act";
import { api, runHref, type IngestReport } from "../_lib/api";
import { LiveRun } from "../runs/live-run-view";
import { IngestResult, statuses } from "../runs/runner";
import type { IngestStart } from "./api";

/*
 * After a load (TC.13): the ingest the API started by itself, live, then « Lancer l'analyse », which starts the
 * analysis only (never prioritize) through the same route as the Runs page, live here too. Both are drawn by the
 * runner's own live view (`LiveRun`, `useRunTrace`): one way to watch a run in the console. One run at a time: the
 * button waits while anything runs (the runner's status poll), and the API still answers 409 if one slips in.
 */

type Graph = "ingest" | "analyze";
type Followed = { runId: number | null; trace: RunTrace; summary: RunSummary };

/** One run's live trace, summarised on its graph's nodes (`GET /console/graphs`), the way the runner does it. */
function useFollowedRun(runId: number | null, graph: Graph): Followed {
  const queryClient = useQueryClient();
  const graphs = useQuery({ queryKey: ["graphs"], queryFn: api.graphs, staleTime: Infinity });
  const trace = useRunTrace(runId, () => {
    for (const queryKey of [["runs"], ["data"], ["runner", "status"]]) void queryClient.invalidateQueries({ queryKey });
  });
  const nodes = graphs.data?.find((g) => g.name === graph)?.nodes;
  return { runId, trace, summary: summarize(trace.events, nodes?.map((node) => ({ id: node, nodes: [node] }))) };
}

/** Still going: started, no end event yet, and its trace still readable. */
const isFollowing = (run: Followed) => run.runId !== null && run.summary.end === null && !run.trace.lost;

/** A followed run: its name and state on one line, the live view, then what it reported (`children`). */
function RunPanel({ title, run, children }: { title: string; run: Followed & { runId: number }; children?: ReactNode }) {
  const { runId, trace, summary } = run;
  return (
    <section aria-label={`${title} #${runId}`} className="space-y-3 rounded-lg border bg-background p-4">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="font-mono font-medium">
          {title} #{runId}
        </span>
        {isFollowing(run) && <InfoChip className="animate-pulse text-[11px]">running</InfoChip>}
        {summary.end?.type === "done" && (
          <InfoChip className="text-[11px]">
            done
          </InfoChip>
        )}
        {summary.end?.type === "error" && (
          <Badge variant="destructive" className="text-[11px]">
            failed
          </Badge>
        )}
        <Link href={runHref(runId)} className="ml-auto text-muted-foreground underline-offset-4 hover:text-foreground hover:underline">
          steps and calls in Runs
        </Link>
      </div>
      <LiveRun runId={runId} events={trace.events} summary={summary} elapsed={trace.elapsed} />
      {trace.lost && (
        <p className="text-xs text-warn">
          The live trace of run #{runId} is gone (the API restarted, or the run is too old): see the Runs tab.
        </p>
      )}
      {children}
    </section>
  );
}

/** Why « Lancer l'analyse » waits, or null when it can start. */
function analysisBlocked(ingest: Followed, analysis: Followed, anyRunning: boolean | undefined): string | null {
  if (isFollowing(ingest)) return "Waits for the ingest to finish.";
  if (ingest.summary.end?.type === "error") return "The ingest failed: see its error above, then run it again from Pipeline › Ingest.";
  if (isFollowing(analysis) || anyRunning) return "A run is going on: one at a time.";
  if (anyRunning === undefined) return "Checking what runs…";
  return null;
}

/** The ingest a load started (or why none did), then the analysis on demand. */
export function AfterLoad({ ingest }: { ingest: IngestStart }) {
  const queryClient = useQueryClient();
  const status = useQuery({ queryKey: ["runner", "status"], queryFn: statuses, refetchInterval: 5_000 });
  const ingestRun = useFollowedRun(ingest.run_id, "ingest");
  const [analysisId, setAnalysisId] = useState<number | null>(null);
  const analysisRun = useFollowedRun(analysisId, "analyze");
  const canAct = useCanAct();
  const start = useMutation({
    mutationFn: api.startAnalysis,
    onSuccess: (r) => {
      setAnalysisId(r.run_id);
      void queryClient.invalidateQueries({ queryKey: ["runner", "status"] });
    },
  });

  if (ingest.run_id === null) return null; // the report's `next` line says why and where to run it

  const anyRunning = status.data && Object.values(status.data).some((s) => s?.running);
  const blocked = start.isPending ? "Starting…" : analysisBlocked(ingestRun, analysisRun, anyRunning);
  const ingestReport = ingestRun.summary.end?.type === "done" ? (ingestRun.summary.end.report as IngestReport) : null;
  const refusal = start.error && `Analysis refused. ${start.error instanceof ApiError ? `HTTP ${start.error.status}: ` : ""}${start.error.message}`;

  return (
    <div className="space-y-3">
      <RunPanel title="Ingest" run={{ ...ingestRun, runId: ingest.run_id }}>
        {ingestReport && <IngestResult report={ingestReport} />}
      </RunPanel>

      <div className="flex flex-wrap items-center gap-3">
        <Button
          className={cn(!canAct && READ_ONLY_HOVER)}
          disabled={blocked !== null || !canAct}
          onClick={() => start.mutate()}
          title={actionTitle(canAct, blocked ?? undefined)}
        >
          {start.isPending || isFollowing(analysisRun) ? <LoaderCircle className="animate-spin" aria-hidden /> : <Play aria-hidden />}
          Lancer l&apos;analyse
        </Button>
        <p className="text-xs text-muted-foreground">
          {blocked ?? "Reads each new feedback on the active model, then groups its needs into requests and themes. Prioritize has its own page: Pipeline › Prioritize."}
        </p>
      </div>
      {refusal && <p className="text-xs text-bad">{refusal}</p>}

      {analysisId !== null && <RunPanel title="Analysis" run={{ ...analysisRun, runId: analysisId }} />}
    </div>
  );
}
