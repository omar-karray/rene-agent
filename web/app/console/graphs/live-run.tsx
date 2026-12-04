"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, ListOrdered, Play } from "lucide-react";
import { useState, type ReactNode } from "react";
import { RunProgress, type RunProgressText } from "@/components/run-progress";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError } from "@/lib/api";
import { summarize, useRunTrace, type TraceEvent } from "@/lib/run-trace";
import { api, type IngestReport } from "../_lib/api";

type Graph = "ingest" | "analyze" | "prioritize";
const STARTS: Record<Graph, () => Promise<{ run_id: number }>> = {
  ingest: api.startIngest,
  analyze: api.startAnalysis,
  prioritize: api.startPrioritize,
};

const TEXT: RunProgressText = {
  step: (node) => node,
  states: { waiting: "waiting", running: "running", done: "done", failed: "failed", skipped: "not reached" },
  calls: (count, failed) => `model calls ${count}${failed ? ` (${failed} failed)` : ""}`,
  elapsed: (seconds) => `${seconds.toFixed(1)} s`,
  duration: (seconds) => `${seconds.toFixed(1)} s`,
  error: "Error:",
};

/** One line for an ingest run: what each channel added, and any channel that could not be read. */
function IngestResult({ report }: { report: IngestReport }) {
  const channels = Object.entries(report.channels);
  return (
    <p className="text-xs tabular-nums">
      Ingest <span className="font-mono">#{report.run_id}</span>: <strong>{report.total.new}</strong> new,{" "}
      {report.total.skipped} already there,{report.relayed > 0 && ` ${report.relayed} relayed by staff linked,`}{" "}
      {report.seconds.toFixed(1)} s ·{" "}
      {channels.map(([name, c]) => `${name} +${c.new}`).join(" · ")}
      {channels
        .filter(([, c]) => c.error)
        .map(([name, c]) => (
          <span key={name} className="block text-red-600">
            {name}: {c.error}
          </span>
        ))}
    </p>
  );
}

function graphOf(events: TraceEvent[]): string | undefined {
  const first = events[0];
  return first?.type === "run" ? first.graph : undefined;
}

/** A refusal in plain words: 409 says another run of that graph (or an analysis, for prioritize) is going on. */
function refusal(graph: Graph | undefined, error: Error): string {
  const status = error instanceof ApiError ? `HTTP ${error.status}: ` : "";
  return `Run ${graph ?? ""} refused. ${status}${error.message}`;
}

/** Ingest, analyze and prioritize, started here and followed live, one at a time. */
export function LiveRun() {
  const queryClient = useQueryClient();
  const graphs = useQuery({ queryKey: ["graphs"], queryFn: api.graphs, staleTime: Infinity });
  const [runId, setRunId] = useState<number | null>(null);
  const start = useMutation({ mutationFn: (graph: Graph) => STARTS[graph](), onSuccess: (r) => setRunId(r.run_id) });
  const trace = useRunTrace(runId, () => {
    void queryClient.invalidateQueries({ queryKey: ["runs"] });
    void queryClient.invalidateQueries({ queryKey: ["data"] });
  });

  const graph = graphOf(trace.events) ?? start.variables;
  const nodes = graphs.data?.find((g) => g.name === graph)?.nodes;
  const s = summarize(trace.events, nodes?.map((node) => ({ id: node, nodes: [node] })));
  const running = runId !== null && s.end === null && !trace.lost;
  const busy = running || start.isPending;
  const ingestReport = graph === "ingest" && s.end?.type === "done" ? (s.end.report as IngestReport) : null;

  const button = (name: Graph, label: string, icon: ReactNode, variant: "default" | "outline" = "outline") => (
    <Button size="sm" variant={variant} disabled={busy} onClick={() => start.mutate(name)}>
      {icon} {start.isPending && start.variables === name ? "Starting…" : label}
    </Button>
  );

  return (
    <Card size="sm">
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2">
          Live run
          {runId !== null && (
            <span className="font-mono text-xs text-muted-foreground">
              {graph} #{runId}
            </span>
          )}
          {running && <Badge className="animate-pulse text-[11px]">running</Badge>}
          {s.end?.type === "done" && (
            <Badge variant="secondary" className="text-[11px]">
              done
            </Badge>
          )}
          {s.end?.type === "error" && (
            <Badge variant="destructive" className="text-[11px]">
              failed
            </Badge>
          )}
          <span className="ml-auto flex gap-2">
            {button("ingest", "Run ingest", <Download className="size-3.5" />)}
            {button("analyze", "Run analyze", <Play className="size-3.5" />)}
            {button("prioritize", "Run prioritize", <ListOrdered className="size-3.5" />)}
          </span>
        </CardTitle>
        <CardDescription>
          Ingest pulls the four channels (Mailpit, Plane intake and comments, in-app drops) into the feedback table: no
          model, a few seconds, a re-run adds 0. Analyze then reads the feedback not read yet with the active model (one
          call each), embeds it, groups what no theme holds and names new groups; nothing new: done in a second, no model
          call. Prioritize assesses, proposes MoSCoW for and explains every request (about three calls each, no lens),
          like the Priorisation screen&apos;s button. One run at a time from this card; the API refuses a second run
          (409).
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {start.error && <p className="text-xs text-red-600">{refusal(start.variables, start.error)}</p>}
        {runId === null ? (
          <p className="text-xs text-muted-foreground">
            Runs started here are followed live, node by node. Runs from `make ingest`, `make analyze` or another
            process appear in the table below when they end.
          </p>
        ) : (
          <>
            <RunProgress summary={s} elapsed={trace.elapsed} text={TEXT} mono />
            {trace.lost && (
              <p className="text-xs text-amber-700">
                The live trace of run #{runId} is gone (the API restarted, or the run is too old): see the table.
              </p>
            )}
            {ingestReport && <IngestResult report={ingestReport} />}
            {s.end?.type === "done" && (
              <p className="text-xs text-muted-foreground">
                Finished: see run #{runId} in the table for its steps and calls.
              </p>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}
