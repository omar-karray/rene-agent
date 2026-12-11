"use client";

import { useMutation, useQuery, useQueryClient, type UseQueryResult } from "@tanstack/react-query";
import { Database, LoaderCircle } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { InfoChip } from "@/components/kit/info-chip";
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
import { actionTitle } from "@/lib/account";
import type { LlmHealth } from "@/lib/health";
import { summarize, useRunTrace, type TraceEvent } from "@/lib/run-trace";
import { cn } from "@/lib/utils";
import {
  api,
  KNOWLEDGE_NODES,
  RESET_NODES,
  runHref,
  DEFAULT_RESET,
  SEED_TARGETS,
  type IngestReport,
  type KnowledgeIndexStatus,
  type KnowledgeReport,
  type ResetReport,
  type ResetChoice,
  type GraphModel,
  type RunStatus,
  type RunView,
  type SeedReport,
} from "../_lib/api";
import { ModelChip } from "../_components/ai";
import { READ_ONLY_HOVER, useCanAct } from "../_components/can-act";
import { ModelPicker, useModels } from "../_components/model-picker";
import { isPipelineAction, PIPELINE, PIPELINE_BY_ID, stageOf, type ActionId, type PipelineAction, type Stage } from "./actions";
import { LiveRun } from "./live-run-view";
import { ResetDialog } from "./reset-dialog";
import { ago, grouped, highlights, runState } from "./run-format";
import { ObjectKey } from "@/components/object-key";
import { formatKey } from "@/lib/keys";

/*
 * The runner of one stage page (TC.23, `STAGES` in `actions.ts`): the stage's actions, each with its last run and a
 * Run button, then the live progress of the run going on when it is one of the stage's (René at work,
 * `live-run-view.tsx`). The Runs page shows the same live view for any run, without the buttons (`LivePanel`). One run
 * at a time across the whole pipeline: the self-hosted server runs one model, sequentially, and a reset clears what
 * analysis and prioritize write, so while anything runs (started on any stage page, on a product screen, or elsewhere
 * in the API) every Run button waits, and the page says which run holds it. The API refuses overlaps on its own too
 * (409). The checks have their own page, Utilities (`checks.tsx`).
 */

/** The nodes of the runs that are not graphs, for the progress view; the graphs' come from `GET /console/graphs`. */
const NODES: Partial<Record<ActionId, readonly string[]>> = {
  seed: SEED_TARGETS,
  reset: RESET_NODES,
  knowledge: KNOWLEDGE_NODES,
};

/** Each action's `GET …/run`; one that cannot be read is left out (the others still tell what runs). */
export async function statuses(): Promise<Partial<Record<ActionId, RunStatus>>> {
  const settled = await Promise.allSettled(PIPELINE.map((a) => a.status()));
  return Object.fromEntries(
    PIPELINE.flatMap((a, i) => {
      const result = settled[i];
      return result.status === "fulfilled" ? [[a.id, result.value]] : [];
    }),
  );
}

/**
 * The model a graph's next run uses (its choice in the console, else the environment default), and why it cannot run
 * now (then Analysis and Prioritize are refused here, before the API). ADR-062.
 */
type ModelState = { provider: string; model: string; blocked: string | null };

function modelState(llm: LlmHealth, graph?: GraphModel): ModelState {
  const id = graph?.provider ?? llm.default;
  const p = llm.providers.find((candidate) => candidate.provider === id);
  if (!p) return { provider: id, model: "not configured", blocked: `No ${id} model is configured.` };
  if (p.refusal !== null && !p.locked) return { provider: p.provider, model: p.model, blocked: p.refusal };
  if (p.locked) return { provider: p.provider, model: p.model, blocked: `${p.provider} is locked: a cloud model without its PII masker.` };
  if (p.status !== "ok") {
    const why = p.status.replace("_", " ");
    return { provider: p.provider, model: p.model, blocked: `The ${p.provider} model is ${why}${p.detail ? `: ${p.detail}` : "."}` };
  }
  return { provider: p.provider, model: p.model, blocked: null };
}

// ── results ─────────────────────────────────────────────────────────────────────────────────────────

export function IngestResult({ report }: { report: IngestReport }) {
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

function ResetResult({ report }: { report: ResetReport }) {
  return (
    <div className="space-y-1 text-xs tabular-nums">
      <p>
        Reset from <strong>{report.scope}</strong>
        {report.forget_po ? ", the PO's decisions forgotten," : ", the PO's decisions kept,"} in{" "}
        {report.seconds.toFixed(1)} s. Next: Analysis, then Prioritize.
      </p>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 font-mono">
        <li>
          plane work items <span className="text-muted-foreground">−{report.plane_deleted.length}</span>
        </li>
        {Object.entries(report.cleared).map(([what, count]) => (
          <li key={what}>
            {what} <span className="text-muted-foreground">−{count}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function KnowledgeResult({ report }: { report: KnowledgeReport }) {
  return (
    <div className="space-y-1 text-xs tabular-nums">
      <p>
        <strong>{report.chunks}</strong> sections from {report.pages} pages in {report.seconds.toFixed(1)} s,{" "}
        {report.embedded} embedded.
      </p>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 font-mono">
        <li>
          added <span className="text-muted-foreground">+{report.added}</span>
        </li>
        <li>
          updated <span className="text-muted-foreground">~{report.updated}</span>
        </li>
        <li>
          removed <span className="text-muted-foreground">−{report.removed}</span>
        </li>
        <li>
          unchanged <span className="text-muted-foreground">{report.unchanged}</span>
        </li>
      </ul>
    </div>
  );
}

// ── the knowledge index's status (TU.4 B1.1) ───────────────────────────────────────────────────────

function StateLine({ tone, title, children }: { tone: "ok" | "warn" | "bad" | "idle"; title?: string; children: ReactNode }) {
  return (
    <p className="flex min-w-0 items-baseline gap-1.5 text-xs tabular-nums" title={title}>
      <span
        aria-hidden
        className={cn(
          "inline-block size-2 shrink-0 rounded-full",
          tone === "ok" && "bg-ok-dot",
          tone === "warn" && "bg-warn-dot",
          tone === "bad" && "bg-bad-dot",
          tone === "idle" && "animate-pulse bg-muted-foreground/50",
        )}
      />
      <span className={cn("min-w-0 truncate", tone === "bad" && "text-bad")}>{children}</span>
    </p>
  );
}

/** « up to date · 829 sections », or what a rebuild would do: read by the API from the sources' hashes, no model. */
function KnowledgeState({ status, running }: { status: UseQueryResult<KnowledgeIndexStatus>; running: boolean }) {
  const s = status.data;
  if (!s) return <StateLine tone="idle">{status.error ? "status unknown: the API did not answer" : "status: checking…"}</StateLine>;
  if (s.state === "unavailable" || s.index === null) {
    return (
      <StateLine tone="bad" title={s.detail ?? undefined}>
        unavailable · {s.detail}
      </StateLine>
    );
  }
  const i = s.index;
  if (s.state === "up_to_date") {
    return (
      <StateLine tone="ok">
        <strong>up to date</strong> · {grouped(i.sections)} sections from {i.pages} pages
      </StateLine>
    );
  }
  const behind = [
    i.stale > 0 && `${i.stale} stale`,
    i.missing > 0 && `${grouped(i.missing)} missing`,
    i.orphan > 0 && `${i.orphan} orphan`,
  ].filter(Boolean);
  return (
    <StateLine tone="warn">
      <strong>{behind.join(", ")}</strong> · {running ? "rebuilding" : "rebuild"}
      <span className="text-muted-foreground"> · embeds {grouped(i.to_embed)}</span>
    </StateLine>
  );
}

/** The newer of two readings of an action's last run (the runs list may have pushed an old one out). */
function newest(a: RunView | null | undefined, b: RunView | null | undefined): RunView | undefined {
  if (!a) return b ?? undefined;
  if (!b) return a;
  return a.id >= b.id ? a : b;
}

function graphOf(events: TraceEvent[]): string | undefined {
  const first = events[0];
  return first?.type === "run" ? first.graph : undefined;
}

/** A refusal in plain words: a 409 says another run is in the way. */
function refusal(action: ActionId | undefined, error: Error): string {
  const status = error instanceof ApiError ? `HTTP ${error.status}: ` : "";
  return `${action ? PIPELINE_BY_ID[action].label : "Run"} refused. ${status}${error.message}`;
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
  status,
  picker,
}: {
  index: number;
  action: PipelineAction;
  last: RunView | undefined;
  now: number;
  model: ModelState | null;
  running: boolean;
  starting: boolean;
  disabled: boolean;
  onRun: () => void;
  /** A status of what the action keeps up to date (the knowledge index), above its last run. */
  status?: ReactNode;
  /** The graph's model chip with its dropdown (ADR-062), instead of the plain chip, once the console's choice is read. */
  picker?: ReactNode;
}) {
  const blocked = action.usesModel ? (model?.blocked ?? null) : null;
  const canAct = useCanAct();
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
          className={cn("ml-auto", !canAct && READ_ONLY_HOVER)}
          disabled={disabled || blocked !== null || !canAct}
          onClick={onRun}
          title={actionTitle(canAct, blocked ?? undefined)}
        >
          {running || starting ? <LoaderCircle className="animate-spin" aria-hidden /> : <Icon aria-hidden />}
          {running ? "Running" : starting ? "Starting" : (action.verb ?? "Run")}
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">{action.blurb}</p>
      <div className="mt-auto space-y-1.5 pt-1">
        {status}
        {action.usesModel ? (
          (picker ??
          (model ? (
            <ModelChip provider={model.provider} model={model.model} />
          ) : (
            <span className="text-[11px] text-muted-foreground">model: checking…</span>
          )))
        ) : (
          <span className="font-mono text-[11px] text-muted-foreground">{action.engine ?? "no model"}</span>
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
              <ObjectKey type="run" id={last.id} />{" "}
              <span className="text-muted-foreground">
                {ago(last.started_at, now)}
                {last.seconds !== null && ` · ${last.seconds.toFixed(1)} s`}
              </span>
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

// ── the run going on, as every page that shows one reads it ─────────────────────────────────────────

type Launch = { id: ActionId; reset: ResetChoice };

/**
 * The pipeline's one run at a time, as a page sees it: every action's status poll, the run followed live (the one going
 * on in the API, else the last one started or seen ending here), its trace summarised on its graph's nodes, and whether
 * anything holds the Run buttons. The stage pages and the Runs page all read it, so they agree on what runs.
 */
function usePipelineRun() {
  const queryClient = useQueryClient();
  const graphs = useQuery({ queryKey: ["graphs"], queryFn: api.graphs, staleTime: Infinity });
  const status = useQuery({ queryKey: ["runner", "status"], queryFn: statuses, refetchInterval: 5_000 });
  const [followed, setFollowed] = useState<number | null>(null);
  const start = useMutation({
    mutationFn: ({ id, reset }: Launch) => PIPELINE_BY_ID[id].start(reset),
    onSuccess: (r) => setFollowed(r.run_id),
  });

  // A run going on in the API (started here, on another stage page, on a product screen, before a reload) is followed
  // first; once it ends, the last run followed stays on show until the next one.
  const runningNow = PIPELINE.find((a) => status.data?.[a.id]?.running);
  const live = runningNow ? (status.data?.[runningNow.id]?.run_id ?? null) : null;
  const runId = live ?? followed;
  const trace = useRunTrace(runId, (id) => {
    setFollowed(id);
    for (const queryKey of [["runs"], ["data"], ["runner", "status"], ["knowledge", "status"]]) {
      void queryClient.invalidateQueries({ queryKey });
    }
  });

  const graph = graphOf(trace.events) ?? runningNow?.id ?? start.variables?.id;
  const nodes = (isPipelineAction(graph) && NODES[graph]) || graphs.data?.find((g) => g.name === graph)?.nodes;
  const summary = summarize(trace.events, nodes?.map((node) => ({ id: node, nodes: [node] })));
  const following = runId !== null && summary.end === null && !trace.lost;
  const busy = start.isPending || following || runningNow !== undefined;
  const running = following ? graph : runningNow?.id;
  return { start, runId, trace, graph, summary, following, busy, running };
}
type PipelineRun = ReturnType<typeof usePipelineRun>;

/** Whether a run uses the model now (Analysis or Prioritize), from the status poll: the model check waits for it. */
export function useModelBusy(): boolean {
  const status = useQuery({ queryKey: ["runner", "status"], queryFn: statuses, refetchInterval: 5_000 });
  return PIPELINE.some((a) => a.usesModel && status.data?.[a.id]?.running);
}

/** The run followed: its name and state on one line, René at work, then what it reported once done. */
function FollowedRun({ run }: { run: PipelineRun & { runId: number } }) {
  const { runId, graph, trace, summary, following } = run;
  const done = summary.end?.type === "done" ? summary.end.report : null;
  return (
    <>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="font-mono font-medium">
          {isPipelineAction(graph) ? PIPELINE_BY_ID[graph].label : graph} {formatKey("run", runId)}
        </span>
        {following && <InfoChip className="animate-pulse text-[11px]">running</InfoChip>}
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
          The live trace of {formatKey("run", runId)} is gone (the API restarted, or the run is too old): see it in Runs.
        </p>
      )}
      {done && graph === "ingest" && <IngestResult report={done as IngestReport} />}
      {done && graph === "seed" && <SeedResult report={done as SeedReport} />}
      {done && graph === "reset" && <ResetResult report={done as ResetReport} />}
      {done && graph === "knowledge" && <KnowledgeResult report={done as KnowledgeReport} />}
    </>
  );
}

/** A run of another stage holds this page's buttons: which one, and the page that follows it. */
function HeldBy({ run }: { run: PipelineRun & { runId: number } }) {
  const stage = stageOf(run.running);
  const label = isPipelineAction(run.running) ? PIPELINE_BY_ID[run.running].label : (run.running ?? "A run");
  return (
    <p className="text-xs text-muted-foreground">
      <span className="font-mono font-medium text-foreground">
        {label} {formatKey("run", run.runId)}
      </span>{" "}
      is running: one action at a time, so the buttons here wait for it.{" "}
      <Link href={stage?.href ?? runHref(run.runId)} className="underline-offset-4 hover:text-foreground hover:underline">
        Follow it on {stage ? `the ${stage.label} page` : "Runs"}
      </Link>
      .
    </p>
  );
}

// ── the runner of a stage page ──────────────────────────────────────────────────────────────────────

export function Runner({ runs, stage }: { runs: UseQueryResult<RunView[]>; stage: Stage }) {
  const llm = useQuery({ queryKey: ["health", "llm"], queryFn: productApi.llmHealth, refetchInterval: 30_000 });
  const hasKnowledge = stage.actions.includes("knowledge");
  // The index against its sources: cheap (hashes, no model), re-read when a run ends and every half minute.
  const knowledge = useQuery({
    queryKey: ["knowledge", "status"],
    queryFn: api.knowledgeIndex,
    refetchInterval: 30_000,
    enabled: hasKnowledge,
  });
  const [confirming, setConfirming] = useState<"seed" | "reset" | null>(null);
  const pipeline = usePipelineRun();
  const { start, runId, graph, busy, running } = pipeline;
  // Each graph's own model (ADR-062): its choice in the console, else the environment default.
  const models = useModels();
  const choiceOf = (id: ActionId) => models.data?.graphs.find((g) => g.graph === id);
  const modelOf = (id?: ActionId) => (llm.data ? modelState(llm.data, id && choiceOf(id)) : null);
  const fallback = modelOf();
  const usesModel = stage.actions.some((id) => PIPELINE_BY_ID[id].usesModel);
  // The run followed is shown here when it is one of this stage's; a run of another stage only says it holds the page.
  const ours = runId !== null && stage.actions.some((id) => id === graph);
  const heldElsewhere = runId !== null && !ours && running !== undefined;

  const run = (action: PipelineAction) =>
    action.confirm ? setConfirming(action.id === "seed" ? "seed" : "reset") : start.mutate({ id: action.id, reset: DEFAULT_RESET });
  const launch = (launched: Launch) => {
    setConfirming(null);
    start.mutate(launched);
  };
  const lastRun = (id: ActionId) => runs.data?.find((r) => r.graph === id);
  const cell = (id: ActionId) => {
    const action = PIPELINE_BY_ID[id];
    const isKnowledge = id === "knowledge";
    const choice = choiceOf(id);
    return (
      <ActionCell
        key={id}
        index={PIPELINE.indexOf(action)}
        action={action}
        last={isKnowledge ? newest(knowledge.data?.last, lastRun(id)) : lastRun(id)}
        now={runs.dataUpdatedAt}
        model={modelOf(id)}
        running={running === id}
        starting={start.isPending && start.variables?.id === id}
        disabled={busy}
        onRun={() => run(action)}
        status={isKnowledge ? <KnowledgeState status={knowledge} running={running === id} /> : undefined}
        picker={choice && models.data ? <ModelPicker graph={choice} view={models.data} /> : undefined}
      />
    );
  };

  return (
    <section className="overflow-hidden rounded-xl border bg-background" aria-label="Runner">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b px-4 py-3">
        <h2 className="text-sm font-semibold">Runner</h2>
        <p className="text-xs text-muted-foreground">
          One action at a time across the whole pipeline.
          {usesModel &&
            " Each graph runs on its own model, chosen on its cell or its card (a chat on the same self-hosted server as a run waits, « en file »)."}
        </p>
        {usesModel && (
          <span className="ml-auto flex items-center gap-2 text-xs text-muted-foreground">
            environment default
            {fallback ? <ModelChip provider={fallback.provider} model={fallback.model} /> : llm.error ? "unknown" : "…"}
          </span>
        )}
      </header>

      {/* Hairlines between the cells in any layout: the grid's 1 px gaps show the border colour behind them. */}
      <div className={cn("grid gap-px bg-border", stage.actions.length > 1 && "md:grid-cols-2")}>{stage.actions.map(cell)}</div>

      <div className="space-y-3 border-t bg-muted/20 px-4 py-3">
        {start.error && <p className="text-xs text-bad">{refusal(start.variables?.id, start.error)}</p>}
        {ours ? (
          <FollowedRun run={{ ...pipeline, runId }} />
        ) : heldElsewhere ? (
          <HeldBy run={{ ...pipeline, runId }} />
        ) : (
          <p className="text-xs text-muted-foreground">
            A run started here or on a product screen is followed live, node by node. Runs from{" "}
            <code className="font-mono">make</code> targets or Studio appear in the runs below when they end.
          </p>
        )}
      </div>

      {stage.actions.includes("seed") && (
        <Dialog open={confirming === "seed"} onOpenChange={(open) => setConfirming(open ? "seed" : null)}>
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
              <Button variant="outline" onClick={() => setConfirming(null)}>
                Cancel
              </Button>
              <Button onClick={() => launch({ id: "seed", reset: DEFAULT_RESET })}>
                <Database aria-hidden /> Load seed
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      )}

      {stage.actions.includes("reset") && (
        <ResetDialog
          open={confirming === "reset"}
          onOpenChange={(open) => setConfirming(open ? "reset" : null)}
          onConfirm={(reset) => launch({ id: "reset", reset })}
        />
      )}
    </section>
  );
}

// ── the Runs page's live view ───────────────────────────────────────────────────────────────────────

/** The run going on, whichever stage it belongs to, followed live without the Run buttons (those are on its page). */
export function LivePanel() {
  const pipeline = usePipelineRun();
  const { runId, graph } = pipeline;
  const stage = stageOf(graph);
  return (
    <section className="overflow-hidden rounded-xl border bg-background" aria-label="Live run">
      <header className="flex flex-wrap items-baseline gap-x-4 gap-y-1 border-b px-4 py-3">
        <h2 className="text-sm font-semibold">Live run</h2>
        <p className="text-xs text-muted-foreground">
          The pipeline&apos;s run going on, wherever it was started, followed node by node.
          {stage && (
            <>
              {" "}
              Its actions are on{" "}
              <Link href={stage.href} className="underline-offset-4 hover:text-foreground hover:underline">
                Pipeline → {stage.label}
              </Link>
              .
            </>
          )}
        </p>
      </header>
      <div className="space-y-3 bg-muted/20 px-4 py-3">
        {runId === null ? (
          <p className="text-xs text-muted-foreground">
            No run going on. Start one from its stage page under Pipeline; one started on a product screen shows here too.
          </p>
        ) : (
          <FollowedRun run={{ ...pipeline, runId }} />
        )}
      </div>
    </section>
  );
}
