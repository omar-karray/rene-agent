"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Download, Play } from "lucide-react";
import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";
import { api, type IngestReport, TRACE_EVENTS, type TraceEvent } from "../_lib/api";

type NodeLine = { node: string; runs: number; seconds: number; calls: number; running: boolean };

/** Everything the panel shows, derived from the events received so far (the server sends numbers only). */
function summarize(events: TraceEvent[]) {
  const nodes = new Map<string, NodeLine>();
  const line = (node: string) => {
    const found = nodes.get(node) ?? { node, runs: 0, seconds: 0, calls: 0, running: false };
    nodes.set(node, found);
    return found;
  };
  let pending: number | undefined;
  let read = 0;
  let calls = 0;
  let failedCalls = 0;
  for (const e of events) {
    if (e.type === "node_start") line(e.node).running = true;
    if (e.type === "node_end") {
      const n = line(e.node);
      n.running = false;
      n.runs += 1;
      n.seconds += e.seconds;
      if (e.node === "load_unprocessed") pending = e.counts?.pending;
      if (e.node === "embed") read += e.counts?.extracted ?? 0;
    }
    if (e.type === "llm_call") {
      line(e.node).calls += 1;
      calls += 1;
      if (!e.ok) failedCalls += 1;
    }
  }
  const last = events.at(-1);
  return {
    nodes: [...nodes.values()],
    pending,
    read,
    calls,
    failedCalls,
    elapsed: last?.at ?? 0,
    end: last && (last.type === "done" || last.type === "error") ? last : undefined,
  };
}

/** One line for an ingest run: what each channel added, and any channel that could not be read. */
function IngestResult({ report }: { report: IngestReport }) {
  const channels = Object.entries(report.channels);
  return (
    <p className="text-xs tabular-nums">
      Ingest <span className="font-mono">#{report.run_id}</span>: <strong>{report.total.new}</strong> new,{" "}
      {report.total.skipped} already there, {report.seconds.toFixed(1)} s ·{" "}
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

/** Follows one run's trace until `done` or `error` (then closes: EventSource would otherwise reconnect). */
function useTrace(runId: number | null, onEnd: () => void): TraceEvent[] {
  // Events are kept with the run they belong to: a new run starts from an empty list, no reset needed.
  const [trace, setTrace] = useState<{ runId: number | null; events: TraceEvent[] }>({ runId: null, events: [] });
  useEffect(() => {
    if (runId === null) return;
    const source = new EventSource(`/api/runs/${runId}/trace`);
    const receive = (message: MessageEvent<string>) => {
      const event = JSON.parse(message.data) as TraceEvent;
      setTrace((previous) => ({
        runId,
        events: previous.runId === runId ? [...previous.events, event] : [event],
      }));
      if (event.type === "done" || event.type === "error") {
        source.close();
        onEnd();
      }
    };
    TRACE_EVENTS.forEach((type) => source.addEventListener(type, receive));
    return () => source.close();
  }, [runId, onEnd]);
  return trace.runId === runId ? trace.events : [];
}

export function LiveRun() {
  const queryClient = useQueryClient();
  const [runId, setRunId] = useState<number | null>(null);
  const [onEnd] = useState(() => () => {
    void queryClient.invalidateQueries({ queryKey: ["runs"] });
    void queryClient.invalidateQueries({ queryKey: ["data"] });
  });
  const start = useMutation({ mutationFn: api.startAnalysis, onSuccess: (r) => setRunId(r.run_id) });
  const ingest = useMutation({ mutationFn: api.startIngest, onSuccess: onEnd });
  const events = useTrace(runId, onEnd);
  const s = summarize(events);
  const running = runId !== null && !s.end;
  const busy = running || start.isPending || ingest.isPending;

  return (
    <Card size="sm">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          Live run
          {runId !== null && <span className="font-mono text-xs text-muted-foreground">#{runId}</span>}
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
          <Button size="sm" variant="outline" className="ml-auto" disabled={busy} onClick={() => ingest.mutate()}>
            <Download className="size-3.5" /> {ingest.isPending ? "Ingesting…" : "Run ingest"}
          </Button>
          <Button size="sm" disabled={busy} onClick={() => start.mutate()}>
            <Play className="size-3.5" /> Run analyze
          </Button>
        </CardTitle>
        <CardDescription>
          Ingest pulls the four channels (Mailpit, Plane intake and comments, in-app drops) into the feedback table:
          no model, a few seconds, a re-run adds 0. Analyze then reads the feedback not read yet with the active model (one call each), embeds it, groups what no theme holds
          and names new groups. Nothing new: done in a second, no model call.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {start.error && <p className="text-xs text-red-600">{start.error.message}</p>}
        {ingest.error && <p className="text-xs text-red-600">{ingest.error.message}</p>}
        {ingest.data && <IngestResult report={ingest.data} />}
        {runId === null ? (
          <p className="text-xs text-muted-foreground">
            Runs started here are followed live. Runs from `make ingest` or `make analyze` appear in the table below when they end.
          </p>
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-x-6 gap-y-1 text-xs tabular-nums">
              <span>
                read <strong>{s.read}</strong> / {s.pending ?? "…"}
              </span>
              <span>
                model calls <strong>{s.calls}</strong>
                {s.failedCalls > 0 && <span className="text-red-600"> ({s.failedCalls} failed)</span>}
              </span>
              <span>{s.elapsed.toFixed(1)} s</span>
            </div>
            {s.pending !== undefined && s.pending > 0 && <Progress value={(100 * s.read) / s.pending} />}
            <ol className="grid gap-1 text-xs sm:grid-cols-2 lg:grid-cols-3">
              {s.nodes.map((n) => (
                <li
                  key={n.node}
                  className={cn(
                    "flex items-center gap-2 rounded-md border px-2 py-1",
                    n.running ? "border-foreground/40 bg-muted animate-pulse" : "bg-background",
                  )}
                >
                  <span className="font-mono">{n.node}</span>
                  <span className="ml-auto text-muted-foreground tabular-nums">
                    {n.runs > 1 && `×${n.runs} · `}
                    {n.seconds.toFixed(1)} s{n.calls > 0 && ` · ${n.calls} calls`}
                  </span>
                </li>
              ))}
            </ol>
            {s.end?.type === "error" && <p className="text-xs text-red-600">{s.end.detail}</p>}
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
