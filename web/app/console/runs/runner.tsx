"use client";

import { useMutation, useQuery, useQueryClient, type UseQueryResult } from "@tanstack/react-query";
import { Database, Download, ListOrdered, LoaderCircle, Play, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { RunProgress, type RunProgressText } from "@/components/run-progress";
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
import { api as productApi, ApiError } from "@/lib/api";
import type { LlmHealth } from "@/lib/health";
import { summarize, useRunTrace, type TraceEvent } from "@/lib/run-trace";
import { cn } from "@/lib/utils";
import {
  api,
  SEED_TARGETS,
  type IngestReport,
  type RunStatus,
  type RunView,
  type SeedReport,
} from "../_lib/api";
import { ModelChip } from "../_components/ai";
import { ago, highlights, runState } from "./run-format";

/*
 * The runner: the pipeline's actions in order, each with its last run and a Run button, then the live progress of
 * the one running. One at a time: the Mac mini runs one model, sequentially, so while anything runs (started here, on
 * a product screen, or elsewhere in the API) every button waits. The API refuses overlaps on its own too (409).
 */

type ActionId = "seed" | "ingest" | "analyze" | "prioritize"; // also the run's graph name in the `run` table
type Action = {
  id: ActionId;
  label: string;
  blurb: string;
  usesModel: boolean;
  icon: LucideIcon;
  start: () => Promise<{ run_id: number }>;
  status: () => Promise<RunStatus>;
};

const ACTIONS: readonly Action[] = [
  {
    id: "seed",
    label: "Load seed",
    blurb: "The frozen Cadenza dataset into accounts, storage, Mailpit and Plane, like make seed. A re-run creates 0.",
    usesModel: false,
    icon: Database,
    start: api.startSeed,
    status: api.seedStatus,
  },
  {
    id: "ingest",
    label: "Ingest",
    blurb: "The four channels (Mailpit, Plane intake and comments, in-app drops) into the feedback table. A re-run adds 0.",
    usesModel: false,
    icon: Download,
    start: api.startIngest,
    status: api.ingestStatus,
  },
  {
    id: "analyze",
    label: "Analyze",
    blurb: "Read each new feedback (one call each), embed it, group what no theme holds and name the new groups.",
    usesModel: true,
    icon: Play,
    start: api.startAnalysis,
    status: api.analysisStatus,
  },
  {
    id: "prioritize",
    label: "Prioritize",
    blurb: "Assess each request's Impact, score RICE in code, propose MoSCoW and explain the rank (about 3 calls each).",
    usesModel: true,
    icon: ListOrdered,
    start: api.startPrioritize,
    status: api.prioritizeStatus,
  },
];
const ACTION = Object.fromEntries(ACTIONS.map((a) => [a.id, a])) as Record<ActionId, Action>;
const isAction = (graph: string | undefined): graph is ActionId => graph !== undefined && graph in ACTION;

const TEXT: RunProgressText = {
  step: (node) => node,
  states: { waiting: "waiting", running: "running", done: "done", failed: "failed", skipped: "not reached" },
  calls: (count, failed) => `model calls ${count}${failed ? ` (${failed} failed)` : ""}`,
  elapsed: (seconds) => `${seconds.toFixed(1)} s`,
  duration: (seconds) => `${seconds.toFixed(1)} s`,
  error: "Error:",
};

/** Each action's `GET …/run`; one that cannot be read is left out (the others still tell what runs). */
async function statuses(): Promise<Partial<Record<ActionId, RunStatus>>> {
  const settled = await Promise.allSettled(ACTIONS.map((a) => a.status()));
  return Object.fromEntries(
    ACTIONS.flatMap((a, i) => {
      const result = settled[i];
      return result.status === "fulfilled" ? [[a.id, result.value]] : [];
    }),
  );
}

/** The active model, and why it cannot run now (then Analyze and Prioritize are refused here, before the API). */
type ModelState = { provider: string; model: string; blocked: string | null };

function modelState(llm: LlmHealth): ModelState {
  if (llm.active === "replay") {
    return { provider: "replay", model: `${llm.replay.recordings} recordings`, blocked: null };
  }
  const p = llm.providers.find((candidate) => candidate.provider === llm.active);
  if (!p) return { provider: llm.active, model: "not configured", blocked: `No ${llm.active} model is configured.` };
  if (p.locked) return { provider: p.provider, model: p.model, blocked: `${p.provider} is locked: no cloud model before PII masking (TT.1).` };
  if (p.status !== "ok") {
    const why = p.status.replace("_", " ");
    return { provider: p.provider, model: p.model, blocked: `The ${p.provider} model is ${why}${p.detail ? `: ${p.detail}` : "."}` };
  }
  return { provider: p.provider, model: p.model, blocked: null };
}

// ── results ─────────────────────────────────────────────────────────────────────────────────────────

function IngestResult({ report }: { report: IngestReport }) {
  const channels = Object.entries(report.channels);
  return (
    <p className="text-xs tabular-nums">
      <strong>{report.total.new}</strong> new, {report.total.skipped} already there,
      {report.relayed > 0 && ` ${report.relayed} relayed by staff linked,`} {report.seconds.toFixed(1)} s ·{" "}
      <span className="font-mono">{channels.map(([name, c]) => `${name} +${c.new}`).join(" · ")}</span>
      {channels
        .filter(([, c]) => c.error)
        .map(([name, c]) => (
          <span key={name} className="block text-bad">
            {name}: {c.error}
          </span>
        ))}
    </p>
  );
}

function SeedResult({ report }: { report: SeedReport }) {
  return (
    <div className="space-y-1 text-xs tabular-nums">
      <p>
        <strong>{report.created}</strong> created, {report.kept} already there
      </p>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 font-mono">
        {report.targets.flatMap((t) =>
          t.error
            ? [
                <li key={t.target} className="text-bad">
                  {t.target}: {t.error}
                </li>,
              ]
            : t.counts.map((c) => (
                <li key={c.what}>
                  {c.what} <span className="text-muted-foreground">+{c.created}</span>
                </li>
              )),
        )}
      </ul>
    </div>
  );
}

function graphOf(events: TraceEvent[]): { graph?: string; model?: string } {
  const first = events[0];
  return first?.type === "run" ? { graph: first.graph, model: first.model } : {};
}

/** A refusal in plain words: a 409 says another run is in the way. */
function refusal(action: ActionId | undefined, error: Error): string {
  const status = error instanceof ApiError ? `HTTP ${error.status}: ` : "";
  return `${action ? ACTION[action].label : "Run"} refused. ${status}${error.message}`;
}

// ── one action ──────────────────────────────────────────────────────────────────────────────────────

function ActionCell({
  index,
  action,
  last,
  now,
  model,
  running,
  starting,
  disabled,
  onRun,
}: {
  index: number;
  action: Action;
  last: RunView | undefined;
  now: number;
  model: ModelState | null;
  running: boolean;
  starting: boolean;
  disabled: boolean;
  onRun: () => void;
}) {
  const blocked = action.usesModel ? (model?.blocked ?? null) : null;
  const Icon = action.icon;
  const state = last ? runState(last) : null;
  return (
    <div className="relative flex min-w-0 flex-col gap-2 bg-background p-4">
      {running && <span aria-hidden className="absolute inset-x-0 top-0 h-0.5 animate-pulse bg-foreground" />}
      <div className="flex items-center gap-2">
        <span className="font-mono text-[11px] text-muted-foreground tabular-nums">{String(index + 1).padStart(2, "0")}</span>
        <span className="text-sm font-semibold">{action.label}</span>
        <Button
          size="sm"
          variant={running ? "secondary" : "outline"}
          className="ml-auto"
          disabled={disabled || blocked !== null}
          onClick={onRun}
          title={blocked ?? undefined}
        >
          {running || starting ? <LoaderCircle className="animate-spin" aria-hidden /> : <Icon aria-hidden />}
          {running ? "Running" : starting ? "Starting" : "Run"}
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">{action.blurb}</p>
      <div className="mt-auto space-y-1.5 pt-1">
        {action.usesModel ? (
          model ? (
            <ModelChip provider={model.provider} model={model.model} />
          ) : (
            <span className="text-[11px] text-muted-foreground">model: checking…</span>
          )
        ) : (
          <span className="font-mono text-[11px] text-muted-foreground">no model</span>
        )}
        {blocked && <p className="text-xs text-bad">Refused here: {blocked}</p>}
        <p className="text-xs">
          {last && state ? (
            <>
              <span
                className={cn(
                  "mr-1.5 inline-block size-2 rounded-full align-middle",
                  state === "done" ? "bg-ok-dot" : state === "failed" ? "bg-bad-dot" : "animate-pulse bg-warn-dot",
                )}
                aria-label={state}
                title={state}
              />
              <span className="font-mono">#{last.id}</span>{" "}
              <span className="text-muted-foreground">{ago(last.started_at, now)}</span>
              <span className={cn("block truncate text-muted-foreground", state === "failed" && "text-bad")} title={highlights(last)}>
                {state === "running" ? "no end recorded yet" : highlights(last)}
              </span>
            </>
          ) : (
            <span className="text-muted-foreground">
              {action.id === "seed" ? "Never loaded from here (make seed keeps no run row)." : "Never run."}
            </span>
          )}
        </p>
      </div>
    </div>
  );
}

// ── the runner ──────────────────────────────────────────────────────────────────────────────────────

export function Runner({ runs }: { runs: UseQueryResult<RunView[]> }) {
  const queryClient = useQueryClient();
  const graphs = useQuery({ queryKey: ["graphs"], queryFn: api.graphs, staleTime: Infinity });
  const llm = useQuery({ queryKey: ["health", "llm"], queryFn: productApi.llmHealth, refetchInterval: 30_000 });
  const status = useQuery({ queryKey: ["runner", "status"], queryFn: statuses, refetchInterval: 5_000 });
  const [followed, setFollowed] = useState<number | null>(null);
  const [confirmSeed, setConfirmSeed] = useState(false);
  const start = useMutation({
    mutationFn: (id: ActionId) => ACTION[id].start(),
    onSuccess: (r) => setFollowed(r.run_id),
  });

  // A run going on in the API (started here, on a product screen, before a reload) is followed first; once it ends,
  // the last run followed stays on show until the next one.
  const runningNow = ACTIONS.find((a) => status.data?.[a.id]?.running);
  const live = runningNow ? (status.data?.[runningNow.id]?.run_id ?? null) : null;
  const runId = live ?? followed;
  const trace = useRunTrace(runId, (id) => {
    setFollowed(id);
    for (const queryKey of [["runs"], ["data"], ["runner", "status"]]) void queryClient.invalidateQueries({ queryKey });
  });

  const traced = graphOf(trace.events);
  const graph = traced.graph ?? runningNow?.id ?? start.variables;
  const nodes = graph === "seed" ? SEED_TARGETS : graphs.data?.find((g) => g.name === graph)?.nodes;
  const summary = summarize(trace.events, nodes?.map((node) => ({ id: node, nodes: [node] })));
  const following = runId !== null && summary.end === null && !trace.lost;
  const busy = start.isPending || following || runningNow !== undefined;
  const running = following ? graph : runningNow?.id;
  const model = llm.data ? modelState(llm.data) : null;
  const done = summary.end?.type === "done" ? summary.end.report : null;

  const run = (id: ActionId) => (id === "seed" ? setConfirmSeed(true) : start.mutate(id));

  return (
    <section className="overflow-hidden rounded-xl border bg-background" aria-label="Runner">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b px-4 py-3">
        <h2 className="text-sm font-semibold">Runner</h2>
        <p className="text-xs text-muted-foreground">
          The pipeline in order. One action at a time: the Mac mini runs one model, so the others wait.
        </p>
        <span className="ml-auto flex items-center gap-2 text-xs text-muted-foreground">
          active model
          {model ? <ModelChip provider={model.provider} model={model.model} /> : llm.error ? "unknown" : "…"}
        </span>
      </header>

      {/* Hairlines between the cells in any layout: the grid's 1 px gaps show the border colour behind them. */}
      <div className="grid gap-px bg-border md:grid-cols-2 xl:grid-cols-4">
        {ACTIONS.map((action, index) => (
          <ActionCell
            key={action.id}
            index={index}
            action={action}
            last={runs.data?.find((r) => r.graph === action.id)}
            now={runs.dataUpdatedAt}
            model={model}
            running={running === action.id}
            starting={start.isPending && start.variables === action.id}
            disabled={busy}
            onRun={() => run(action.id)}
          />
        ))}
      </div>

      <div className="space-y-3 border-t bg-muted/20 px-4 py-3">
        {start.error && <p className="text-xs text-bad">{refusal(start.variables, start.error)}</p>}
        {runId === null ? (
          <p className="text-xs text-muted-foreground">
            A run started here or on a product screen is followed live, node by node. Runs from <code className="font-mono">make</code> targets or
            Studio appear in the Runs tab when they end.
          </p>
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="font-mono font-medium">
                {isAction(graph) ? ACTION[graph].label : graph} #{runId}
              </span>
              {following && <Badge className="animate-pulse text-[11px]">running</Badge>}
              {summary.end?.type === "done" && (
                <Badge variant="secondary" className="text-[11px]">
                  done
                </Badge>
              )}
              {summary.end?.type === "error" && (
                <Badge variant="destructive" className="text-[11px]">
                  failed
                </Badge>
              )}
              {traced.model && <ModelChip provider={null} model={traced.model} />}
              <Link href="/console/runs?tab=runs" className="ml-auto text-muted-foreground underline-offset-4 hover:text-foreground hover:underline">
                steps and calls in Runs
              </Link>
            </div>
            <RunProgress summary={summary} elapsed={trace.elapsed} text={TEXT} mono />
            {trace.lost && (
              <p className="text-xs text-warn">
                The live trace of run #{runId} is gone (the API restarted, or the run is too old): see the Runs tab.
              </p>
            )}
            {done && graph === "ingest" && <IngestResult report={done as IngestReport} />}
            {done && graph === "seed" && <SeedResult report={done as SeedReport} />}
          </>
        )}
      </div>

      <Dialog open={confirmSeed} onOpenChange={setConfirmSeed}>
        <DialogContent closeLabel="Close">
          <DialogHeader>
            <DialogTitle>Load the seed dataset?</DialogTitle>
            <DialogDescription>
              This writes to the PO&apos;s tools, like <code className="font-mono">make seed</code>. Idempotent: anything already there is kept, so a
              re-run creates nothing.
            </DialogDescription>
          </DialogHeader>
          <ul className="space-y-1 text-xs">
            <li>
              <span className="font-mono">accounts</span> · the customer accounts, in our database
            </li>
            <li>
              <span className="font-mono">storage</span> · the in-app comments, one drop each
            </li>
            <li>
              <span className="font-mono">mailpit</span> · the customer e-mails, to the support inbox
            </li>
            <li>
              <span className="font-mono">plane</span> · project Cadenza: backlog, intake tickets, comments (Plane&apos;s
              rate limit: a first load takes minutes)
            </li>
          </ul>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirmSeed(false)}>
              Cancel
            </Button>
            <Button
              onClick={() => {
                setConfirmSeed(false);
                start.mutate("seed");
              }}
            >
              <Database aria-hidden /> Load seed
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
