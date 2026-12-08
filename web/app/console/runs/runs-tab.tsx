"use client";

import type { UseQueryResult } from "@tanstack/react-query";
import { ChevronDown, ChevronRight } from "lucide-react";
import Link from "next/link";
import { Fragment, useEffect, useRef, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import type { RunView, StepStats } from "../_lib/api";
import { ModelChip } from "../_components/ai";
import { QueryError } from "../_components/status";
import { CallsPanel } from "./calls-panel";
import { duration, highlights, runState } from "./run-format";
import { ObjectKey } from "@/components/object-key";
import { formatKey } from "@/lib/keys";

/** A run (and a node) to open on arrival: `/console/runs?run=61&node=read_feedback` (`runHref`). */
export type LinkedRun = { run: number; node: string | null };

function StepsTable({ runId, steps, openNode }: { runId: number; steps: StepStats[]; openNode: string | null }) {
  const total = steps.reduce((sum, s) => sum + s.seconds, 0);
  const [node, setNode] = useState<string | null>(openNode);
  return (
    <div className="space-y-3">
      <table className="w-full text-xs">
        <thead className="text-left text-muted-foreground">
          <tr>
            <th className="pb-1 font-medium">node</th>
            <th className="pb-1 text-right font-medium">runs</th>
            <th className="pb-1 text-right font-medium">time</th>
            <th className="pb-1 font-medium" />
            <th className="pb-1 text-right font-medium">model calls</th>
            <th className="pb-1 text-right font-medium">errors</th>
          </tr>
        </thead>
        <tbody>
          {steps.map((s) => (
            <tr key={s.node} className="border-t">
              <td className="py-1 font-mono">{s.node}</td>
              <td className="py-1 text-right tabular-nums">{s.runs}</td>
              <td className="py-1 text-right tabular-nums">{duration(s.seconds)}</td>
              <td className="w-1/4 px-3 py-1">
                <div className="h-1.5 rounded bg-muted">
                  <div
                    className="h-1.5 rounded bg-foreground/60"
                    style={{ width: `${total ? (100 * s.seconds) / total : 0}%` }}
                  />
                </div>
              </td>
              <td className="py-1 text-right tabular-nums">
                {s.llm_calls > 0 ? (
                  <button
                    type="button"
                    className="font-medium text-ai underline underline-offset-2 hover:text-ai/80"
                    onClick={() => setNode(node === s.node ? null : s.node)}
                    aria-pressed={node === s.node}
                    title="Show these calls as sent and as answered"
                  >
                    {s.llm_calls}
                  </button>
                ) : (
                  s.llm_calls
                )}
              </td>
              <td className={cn("py-1 text-right tabular-nums", s.errors > 0 && "text-bad")}>{s.errors}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {node && <CallsPanel key={node} runId={runId} node={node} />}
    </div>
  );
}

const STATE_DOT = { done: "bg-ok-dot", failed: "bg-bad-dot", running: "bg-warn-dot animate-pulse" } as const;

function RunsTable({ runs, linked }: { runs: RunView[]; linked: LinkedRun | null }) {
  const [open, setOpen] = useState<number | null>(linked?.run ?? null);
  const linkedRow = useRef<HTMLTableRowElement>(null);
  useEffect(() => {
    linkedRow.current?.scrollIntoView({ block: "start", behavior: "smooth" }); // recent browsers return a promise
  }, []);
  if (runs.length === 0) return <p className="text-sm text-muted-foreground">No run yet.</p>;
  return (
    <div className="scroll-thin overflow-x-auto rounded-lg border bg-background">
      <table className="w-full text-sm">
        <thead className="text-left text-xs text-muted-foreground">
          <tr>
            <th className="w-8 px-3 py-2" />
            <th className="px-3 py-2 font-medium">#</th>
            <th className="px-3 py-2 font-medium">run</th>
            <th className="px-3 py-2 font-medium">model</th>
            <th className="px-3 py-2 font-medium">started</th>
            <th className="px-3 py-2 text-right font-medium">duration</th>
            <th className="px-3 py-2 font-medium">what it did</th>
          </tr>
        </thead>
        <tbody>
          {runs.map((run) => {
            const expanded = open === run.id;
            const steps = run.stats.steps;
            const state = runState(run);
            const isLinked = linked?.run === run.id;
            return (
              <Fragment key={run.id}>
                <tr
                  ref={isLinked ? linkedRow : undefined}
                  className={cn("cursor-pointer border-t hover:bg-muted/50", isLinked && "scroll-mt-20 bg-muted/40")}
                  onClick={() => setOpen(expanded ? null : run.id)}
                  aria-expanded={expanded}
                >
                  <td className="px-3 py-2 text-muted-foreground">
                    {expanded ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}
                  </td>
                  <td className="px-3 py-2">
                    <ObjectKey type="run" id={run.id} />
                  </td>
                  <td className="px-3 py-2 font-mono whitespace-nowrap">
                    <span
                      className={cn("mr-2 inline-block size-2 rounded-full align-middle", STATE_DOT[state])}
                      title={state}
                      aria-label={state}
                    />
                    {run.graph}
                  </td>
                  <td className="max-w-56 px-3 py-2 text-xs">
                    {run.model ? (
                      <ModelChip provider={run.provider} model={run.model} />
                    ) : (
                      <span className="text-muted-foreground">no model</span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-xs whitespace-nowrap tabular-nums">
                    {new Date(run.started_at).toLocaleString()}
                  </td>
                  <td className="px-3 py-2 text-right whitespace-nowrap tabular-nums">{duration(run.seconds)}</td>
                  <td className={cn("px-3 py-2 text-xs", state === "failed" && "text-bad")}>{highlights(run)}</td>
                </tr>
                {expanded && (
                  <tr className="border-t bg-muted/30">
                    <td />
                    <td colSpan={6} className="space-y-3 px-3 py-3">
                      {steps ? (
                        <StepsTable runId={run.id} steps={steps} openNode={isLinked ? linked.node : null} />
                      ) : (
                        <p className="text-xs text-muted-foreground">
                          Recorded before per-node timing existed (TC.3): totals only.
                        </p>
                      )}
                      <details>
                        <summary className="cursor-pointer text-xs text-muted-foreground">raw stats</summary>
                        <pre className="scroll-thin mt-2 overflow-x-auto text-[11px]">
                          {JSON.stringify(run.stats, null, 2)}
                        </pre>
                      </details>
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/**
 * Every run, newest first (the runner's own included): steps per node, then a node's model calls on demand. A stage
 * page lists its graphs' runs only (`only`, TC.23), filtered here from the runs the API returns: the API has no graph
 * filter, so the page asks for as many as it allows.
 */
export function RunsTab({
  runs,
  linked,
  only,
}: {
  runs: UseQueryResult<RunView[]>;
  linked: LinkedRun | null;
  only?: readonly string[];
}) {
  const shown = only ? runs.data?.filter((r) => only.includes(r.graph)) : runs.data;
  const missing = linked !== null && shown !== undefined && !shown.some((r) => r.id === linked.run);
  return (
    <section className="space-y-3">
      <p className="text-xs text-muted-foreground">
        Newest first
        {only ? (
          <>
            , the runs of <span className="font-mono">{only.join(", ")}</span> among the last {runs.data?.length ?? "…"} of every graph (all of them
            in{" "}
            <Link href="/console/runs" className="underline-offset-4 hover:text-foreground hover:underline">
              Runs
            </Link>
            ), from every source
          </>
        ) : (
          ", from every source"
        )}{" "}
        (the stage pages, the product screens, <code className="font-mono">make</code> targets, Studio). Click a run for its steps, then a{" "}
        <span className="text-ai">model-call count</span> for the calls as sent and as answered.
      </p>
      {missing && (
        <p className="text-xs text-warn">
          {formatKey("run", linked.run)} is not among the last {runs.data?.length} runs the console lists.
        </p>
      )}
      {runs.error ? (
        <QueryError error={runs.error} />
      ) : shown ? (
        <RunsTable key={linked?.run ?? 0} runs={shown} linked={linked} />
      ) : (
        <Skeleton className="h-40" />
      )}
    </section>
  );
}
