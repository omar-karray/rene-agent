"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, History, LoaderCircle, Play, Square, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { actionTitle } from "@/lib/account";
import { ApiError } from "@/lib/api";
import {
  canStop,
  comparePair,
  defaultForm,
  formatDelta,
  formatValue,
  groupKinds,
  isActive,
  launchBody,
  localRefusal,
  paramsLine,
  plannedCalls,
  togglePick,
  usageLine,
  type CaseChange,
  type EvalKind,
  type EvalProvider,
  type EvalStatus,
  type HeadlineValue,
  type LaunchForm,
  type LocalJobs,
  type RunSummary,
} from "@/lib/eval-runs";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "../../_components/can-act";
import { ago } from "../../runs/run-format";
import { evalsApi } from "./evals-api";

/**
 * The step evals (TC.32, ADR-095): one card per kind (what it measures, what it costs, its cases with their why), a
 * Run that launches the same runner as its make target inside copilot-api, Stop, and per kind the history of every
 * run (make, console, imported) from the one `eval_run` table, a run case by case, two runs compared. One local job
 * at a time: a launch on the self-hosted server waits while it is busy (the API says why); Mistral never waits.
 */

const SELECT =
  "h-7 rounded-md border bg-background px-1.5 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50 disabled:opacity-50";
const INPUT = cn(SELECT, "w-16 font-mono");
const POLL_MS = 3000;

const STATUS_DOT: Record<EvalStatus, string> = {
  running: "bg-info-dot animate-pulse",
  done: "bg-ok-dot",
  failed: "bg-bad-dot",
  stopped: "bg-warn-dot",
  interrupted: "bg-warn-dot",
};

const CHANGE_TONE: Record<CaseChange["change"], string> = {
  gained: "text-ok",
  lost: "text-bad",
  same: "text-muted-foreground",
  new: "text-info",
  gone: "text-muted-foreground",
  unscored: "text-warn",
};

function refused(error: Error): string {
  return `${error instanceof ApiError ? `HTTP ${error.status}: ` : ""}${error.message}`;
}

function Status({ status }: { status: EvalStatus }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs">
      <span className={cn("inline-block size-2 shrink-0 rounded-full", STATUS_DOT[status])} aria-hidden />
      {status}
    </span>
  );
}

function Headlines({ values, limit }: { values: HeadlineValue[]; limit?: number }) {
  const shown = values.filter((h) => h.value !== null).slice(0, limit);
  if (shown.length === 0) return <span className="text-xs text-muted-foreground">no number</span>;
  return (
    <span className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs">
      {shown.map((h) => (
        <span key={h.key} title={h.better ? `${h.better} is better` : undefined}>
          <span className="text-muted-foreground">{h.label}</span>{" "}
          <span className="font-mono">{formatValue(h.value, h.unit, h.pair)}</span>
        </span>
      ))}
    </span>
  );
}

function Who({ run }: { run: RunSummary }) {
  return (
    <span className="font-mono text-[11px] text-muted-foreground">
      {run.provider ? `${run.provider}${run.model ? ` · ${run.model}` : ""}` : "no model"}
    </span>
  );
}

// ── A kind's card: what it measures, its cases, Run ─────────────────────────────────────────────────

function CaseNotes({ kind }: { kind: EvalKind }) {
  const list = useQuery({ queryKey: ["evals", "cases", kind.id], queryFn: () => evalsApi.cases(kind.id) });
  if (list.isPending) return <p className="text-xs text-muted-foreground">Reading the case file…</p>;
  if (list.error) return <p className="text-xs text-bad">{refused(list.error)}</p>;
  return (
    <div className="space-y-1">
      <p className="font-mono text-[11px] text-muted-foreground">{list.data.file} · read-only</p>
      <ol className="max-h-64 space-y-1 overflow-y-auto pr-1 text-xs">
        {list.data.cases.map((c) => (
          <li key={c.id} className="flex gap-2">
            <code className="shrink-0 font-mono text-[11px]">{c.id}</code>
            <span className="text-muted-foreground">
              {c.why}
              {c.sample && <span className="ml-1 text-warn">(sample answer, not measured)</span>}
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}

function RunForm({ kind, local, onDone }: { kind: EvalKind; local: LocalJobs | undefined; onDone: () => void }) {
  const queryClient = useQueryClient();
  const [form, setForm] = useState<LaunchForm>(() => defaultForm(kind));
  const body = launchBody(kind, form);
  const invalid = "error" in body ? body.error : null;
  const waiting = localRefusal(kind, form.provider, local);
  const calls = "error" in body ? null : plannedCalls(kind, body);
  const launch = useMutation({
    mutationFn: () => ("error" in body ? Promise.reject(new Error(body.error)) : evalsApi.launch(body)),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["evals"] });
      onDone();
    },
  });
  return (
    <div className="space-y-2 rounded-md border bg-muted/30 p-2">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        {kind.providers.length > 0 && (
          <label className="flex items-center gap-1">
            Provider
            <select
              className={SELECT}
              value={form.provider ?? ""}
              onChange={(e) => setForm({ ...form, provider: e.target.value as EvalProvider })}
            >
              {kind.providers.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </label>
        )}
        {kind.repeat && (
          <label className="flex items-center gap-1" title="Rounds over the same cases: the stability">
            Repeat
            <input className={INPUT} inputMode="numeric" value={form.repeat} onChange={(e) => setForm({ ...form, repeat: e.target.value })} />
          </label>
        )}
        {kind.limit && (
          <label className="flex items-center gap-1" title="The first n cases (always the same), or « all »">
            Limit
            <input
              className={INPUT}
              placeholder={kind.default_limit === null ? "all" : String(kind.default_limit)}
              value={form.limit}
              onChange={(e) => setForm({ ...form, limit: e.target.value })}
            />
          </label>
        )}
        {kind.providers.length === 0 && !kind.repeat && !kind.limit && <span className="text-muted-foreground">No parameter.</span>}
      </div>
      <p className="text-xs text-muted-foreground">
        {calls === null ? kind.cost : calls === 0 ? "0 calls: scored by code" : `${calls} model call${calls === 1 ? "" : "s"} (a retry adds one)`}
      </p>
      {(invalid ?? waiting) && <p className="text-xs text-warn">{invalid ?? waiting}</p>}
      {launch.error && <p className="text-xs text-bad">Refused. {refused(launch.error)}</p>}
      <div className="flex gap-2">
        <Button size="sm" disabled={launch.isPending || invalid !== null || waiting !== null} onClick={() => launch.mutate()}>
          {launch.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Play aria-hidden />}
          Start
        </Button>
        <Button size="sm" variant="ghost" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </div>
  );
}

function KindCard({
  kind,
  local,
  now,
  selected,
  onHistory,
}: {
  kind: EvalKind;
  local: LocalJobs | undefined;
  now: number;
  selected: boolean;
  onHistory: () => void;
}) {
  const [running, setRunning] = useState(false);
  const [showCases, setShowCases] = useState(false);
  const canAct = useCanAct();
  const latest = kind.latest;
  return (
    <div className={cn("flex min-w-0 flex-col gap-2 bg-background p-4", selected && "ring-2 ring-inset ring-ring/40")}>
      <div className="flex items-start gap-2">
        <div className="min-w-0">
          <p className="text-sm font-semibold">{kind.title}</p>
          <code className="font-mono text-[11px] text-muted-foreground">{kind.id}</code>
        </div>
        <div className="ml-auto flex shrink-0 gap-1">
          <Button size="sm" variant="ghost" aria-pressed={selected} onClick={onHistory}>
            <History aria-hidden />
            History
          </Button>
          <Button
            size="sm"
            variant="outline"
            aria-expanded={running}
            disabled={!canAct}
            title={actionTitle(canAct)}
            className={cn(!canAct && READ_ONLY_HOVER)}
            onClick={() => setRunning(!running)}
          >
            <Play aria-hidden />
            Run
          </Button>
        </div>
      </div>
      <p className="text-xs">{kind.measures}</p>
      <p className="text-xs text-muted-foreground">
        {kind.cost}
        {kind.cases !== null && (
          <>
            {" · "}
            <button type="button" className="underline underline-offset-2 hover:text-foreground" onClick={() => setShowCases(!showCases)}>
              {kind.cases} cases{showCases ? " (hide)" : ", each with its why"}
            </button>
          </>
        )}
        {kind.cases === null && " · measured on the live data"}
      </p>
      {showCases && <CaseNotes kind={kind} />}
      {running && <RunForm kind={kind} local={local} onDone={() => setRunning(false)} />}
      <div className="mt-auto space-y-1 border-t pt-2">
        {latest ? (
          <>
            <p className="flex flex-wrap items-center gap-x-2 text-xs">
              <Status status={latest.status} />
              <span className="text-muted-foreground">
                #{latest.id} · {ago(latest.started_at, now)} · {latest.source}
              </span>
              <Who run={latest} />
            </p>
            <Headlines values={latest.headlines} limit={3} />
          </>
        ) : (
          <p className="text-xs text-muted-foreground">No run recorded.</p>
        )}
        <code className="block truncate font-mono text-[11px] text-muted-foreground" title={kind.make}>
          {kind.make}
        </code>
      </div>
    </div>
  );
}

// ── A kind's history, a run case by case, two runs compared ─────────────────────────────────────────

function RunDetailView({ id, onClose }: { id: number; onClose: () => void }) {
  const detail = useQuery({
    queryKey: ["evals", "run", id],
    queryFn: () => evalsApi.run(id),
    refetchInterval: (q) => (q.state.data && isActive(q.state.data.status) ? POLL_MS : false),
  });
  return (
    <div className="space-y-2 rounded-md border p-3">
      <div className="flex items-center gap-2">
        <h4 className="text-sm font-semibold">Run #{id}</h4>
        {detail.data && <Status status={detail.data.status} />}
        <Button size="icon-xs" variant="ghost" className="ml-auto" aria-label="Close" onClick={onClose}>
          <X aria-hidden />
        </Button>
      </div>
      {detail.isPending && <p className="text-xs text-muted-foreground">Loading…</p>}
      {detail.error && <p className="text-xs text-bad">{refused(detail.error)}</p>}
      {detail.data && (
        <>
          <p className="flex flex-wrap gap-x-3 text-xs text-muted-foreground">
            <Who run={detail.data} />
            <span>{detail.data.prompts.join(", ") || "no prompt"}</span>
            {paramsLine(detail.data.params) && <span>{paramsLine(detail.data.params)}</span>}
            {usageLine(detail.data) && <span>{usageLine(detail.data)}</span>}
            {detail.data.revision && <span className="font-mono">{detail.data.revision}</span>}
            {detail.data.export && <span className="font-mono">{detail.data.export}</span>}
          </p>
          {detail.data.error && <p className="whitespace-pre-wrap break-words font-mono text-[11px] text-bad">{detail.data.error}</p>}
          <Headlines values={detail.data.headlines} />
          {detail.data.outcomes.length > 0 ? (
            <table className="w-full text-xs">
              <thead className="text-left text-muted-foreground">
                <tr>
                  <th className="py-1 font-medium">Case</th>
                  <th className="py-1 font-medium">Right</th>
                  <th className="py-1 font-medium">Rounds</th>
                </tr>
              </thead>
              <tbody>
                {detail.data.outcomes.map((o) => (
                  <tr key={o.id} className="border-t">
                    <td className="py-0.5 font-mono text-[11px]">{o.id}</td>
                    <td className={cn("py-0.5 font-mono", o.of === 0 ? "text-warn" : o.ok === o.of ? "text-ok" : "text-bad")}>
                      {o.of === 0 ? "unscored" : `${o.ok}/${o.of}`}
                    </td>
                    <td className="py-0.5 font-mono">{o.rounds}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="text-xs text-muted-foreground">No case recorded.</p>
          )}
        </>
      )}
    </div>
  );
}

function CompareView({ before, after }: { before: number; after: number }) {
  const diff = useQuery({ queryKey: ["evals", "compare", before, after], queryFn: () => evalsApi.compare(before, after) });
  if (diff.isPending) return <p className="text-xs text-muted-foreground">Comparing…</p>;
  if (diff.error) return <p className="text-xs text-bad">{refused(diff.error)}</p>;
  const { headlines, cases, prompts_changed, model_changed } = diff.data;
  const moved = cases.filter((c) => c.change !== "same");
  return (
    <div className="space-y-2 rounded-md border p-3">
      <h4 className="text-sm font-semibold">
        #{before} → #{after}
      </h4>
      <p className="text-xs text-muted-foreground">
        {prompts_changed ? `Prompts: ${diff.data.before.prompts.join(", ")} → ${diff.data.after.prompts.join(", ")}. ` : "Same prompts. "}
        {model_changed ? `Model: ${diff.data.before.model ?? "–"} → ${diff.data.after.model ?? "–"}.` : "Same model."}
      </p>
      <table className="w-full text-xs">
        <thead className="text-left text-muted-foreground">
          <tr>
            <th className="py-1 font-medium">Headline</th>
            <th className="py-1 font-medium">Before</th>
            <th className="py-1 font-medium">After</th>
            <th className="py-1 font-medium">Delta</th>
          </tr>
        </thead>
        <tbody>
          {headlines.map((h) => (
            <tr key={h.key} className="border-t">
              <td className="py-0.5">{h.label}</td>
              <td className="py-0.5 font-mono">{formatValue(h.before, h.unit)}</td>
              <td className="py-0.5 font-mono">{formatValue(h.after, h.unit)}</td>
              <td
                className={cn(
                  "py-0.5 font-mono",
                  h.reading === "better" && "text-ok",
                  h.reading === "worse" && "text-bad",
                  h.reading === null && "text-muted-foreground",
                )}
              >
                {formatDelta(h.delta, h.unit)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-xs text-muted-foreground">
        {cases.length - moved.length} case{cases.length - moved.length === 1 ? "" : "s"} unchanged
        {moved.length === 0 ? "." : ", these moved:"}
      </p>
      {moved.length > 0 && (
        <ul className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs">
          {moved.map((c) => (
            <li key={c.id} className={CHANGE_TONE[c.change]}>
              <code className="font-mono text-[11px]">{c.id}</code> {c.change}
              {c.before && c.after && c.before.of > 0 && c.after.of > 0 && (
                <span className="font-mono text-[11px]">
                  {" "}
                  ({c.before.ok}/{c.before.of} → {c.after.ok}/{c.after.of})
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function KindHistory({ kind, now, onClose }: { kind: EvalKind; now: number; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [picked, setPicked] = useState<number[]>([]);
  const [open, setOpen] = useState<number | null>(null);
  const canAct = useCanAct();
  const runs = useQuery({
    queryKey: ["evals", "runs", kind.id],
    queryFn: () => evalsApi.runs(kind.id),
    refetchInterval: (q) => (q.state.data?.some((r) => isActive(r.status)) ? POLL_MS : false),
  });
  const stop = useMutation({
    mutationFn: evalsApi.stop,
    onSettled: () => void queryClient.invalidateQueries({ queryKey: ["evals"] }),
  });
  const pair = runs.data ? comparePair(picked, runs.data) : null;
  return (
    <section className="space-y-3 border-t px-4 py-3" aria-label={`History of ${kind.id}`}>
      <div className="flex flex-wrap items-baseline gap-x-3">
        <h3 className="text-sm font-semibold">History · {kind.title}</h3>
        <p className="text-xs text-muted-foreground">Tick two runs to compare them; click one to read it case by case.</p>
        <Button size="icon-xs" variant="ghost" className="ml-auto" aria-label="Close the history" onClick={onClose}>
          <X aria-hidden />
        </Button>
      </div>
      {stop.error && <p className="text-xs text-bad">Stop refused. {refused(stop.error)}</p>}
      {runs.isPending && <p className="text-xs text-muted-foreground">Loading…</p>}
      {runs.error && <p className="text-xs text-bad">{refused(runs.error)}</p>}
      {runs.data?.length === 0 && <p className="text-xs text-muted-foreground">No run of this kind yet.</p>}
      {runs.data && runs.data.length > 0 && (
        <div className="max-h-96 overflow-y-auto">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-background text-left text-muted-foreground">
              <tr>
                <th className="w-6 py-1" aria-label="Compare" />
                <th className="py-1 font-medium">Run</th>
                <th className="py-1 font-medium">Status</th>
                <th className="py-1 font-medium">Model · prompts</th>
                <th className="py-1 font-medium">Headlines</th>
                <th className="py-1 font-medium">Cost</th>
                <th className="py-1" aria-label="Stop" />
              </tr>
            </thead>
            <tbody>
              {runs.data.map((run) => (
                <tr
                  key={run.id}
                  className={cn("cursor-pointer border-t align-top hover:bg-muted/40", open === run.id && "bg-muted/60")}
                  onClick={() => setOpen(open === run.id ? null : run.id)}
                >
                  <td className="py-1" onClick={(e) => e.stopPropagation()}>
                    <input
                      type="checkbox"
                      aria-label={`Compare run ${run.id}`}
                      checked={picked.includes(run.id)}
                      onChange={() => setPicked(togglePick(picked, run.id))}
                    />
                  </td>
                  <td className="py-1 whitespace-nowrap">
                    <span className="font-mono">#{run.id}</span>{" "}
                    <span className="text-muted-foreground" title={run.started_at}>
                      {ago(run.started_at, now)} · {run.source}
                    </span>
                    {paramsLine(run.params) && <span className="block text-[11px] text-muted-foreground">{paramsLine(run.params)}</span>}
                  </td>
                  <td className="py-1">
                    <Status status={run.status} />
                    {run.error && (
                      <span className="block max-w-48 truncate text-[11px] text-muted-foreground" title={run.error}>
                        {run.error}
                      </span>
                    )}
                  </td>
                  <td className="py-1">
                    <Who run={run} />
                    <span className="block text-[11px] text-muted-foreground">{run.prompts.join(", ")}</span>
                  </td>
                  <td className="py-1">
                    <Headlines values={run.headlines} />
                  </td>
                  <td className="py-1 whitespace-nowrap text-muted-foreground">{usageLine(run)}</td>
                  <td className="py-1" onClick={(e) => e.stopPropagation()}>
                    {canStop(run) && (
                      <Button
                        size="xs"
                        variant="outline"
                        disabled={stop.isPending || !canAct}
                        title={actionTitle(canAct)}
                        className={cn(!canAct && READ_ONLY_HOVER)}
                        onClick={() => stop.mutate(run.id)}
                      >
                        <Square aria-hidden />
                        Stop
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {pair && <CompareView before={pair.before} after={pair.after} />}
      {open !== null && <RunDetailView id={open} onClose={() => setOpen(null)} />}
    </section>
  );
}

// ── The section ─────────────────────────────────────────────────────────────────────────────────────

export function StepEvals() {
  const kinds = useQuery({
    queryKey: ["evals", "kinds"],
    queryFn: evalsApi.kinds,
    refetchInterval: (q) => (q.state.data?.some((k) => k.latest && isActive(k.latest.status)) ? POLL_MS : false),
  });
  const local = useQuery({ queryKey: ["evals", "local"], queryFn: evalsApi.local, refetchInterval: 5000 });
  const [selected, setSelected] = useState<string | null>(null);
  const now = kinds.dataUpdatedAt;
  const shown = kinds.data?.find((k) => k.id === selected);
  return (
    <section className="overflow-hidden rounded-xl border bg-background" aria-label="Step evals">
      <header className="space-y-1 px-4 py-3">
        <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
          <h2 className="flex items-center gap-1.5 text-sm font-semibold">
            <FlaskConical className="size-4" aria-hidden />
            Step evals
          </h2>
          <p className="text-xs text-muted-foreground">
            Each model step measured on fixed cases (or the live data), scored by code. Run launches the same runner as its
            make line, inside copilot-api; every run, from make or from here, lands in one history.
          </p>
        </div>
        <p className="text-xs">
          <span
            className={cn("mr-1.5 inline-block size-2 rounded-full align-middle", local.data?.jobs.length ? "bg-warn-dot" : "bg-ok-dot")}
            aria-hidden
          />
          {local.data === undefined
            ? "Reading the self-hosted server's jobs…"
            : local.data.jobs.length === 0
              ? "Self-hosted server free: one local job at a time, Mistral runs are not limited."
              : `Self-hosted server busy: ${local.data.jobs.join(", ")}. Local runs wait; Mistral runs go.`}
        </p>
      </header>
      {kinds.error && <p className="border-t px-4 py-3 text-xs text-bad">{refused(kinds.error)}</p>}
      {kinds.isPending && <p className="border-t px-4 py-3 text-xs text-muted-foreground">Loading the catalogue…</p>}
      {kinds.data &&
        groupKinds(kinds.data).map(({ group, kinds: members }) => (
          <div key={group} className="border-t">
            <h3 className="px-4 pt-3 pb-2 text-xs font-semibold tracking-wide text-muted-foreground uppercase">{group}</h3>
            <div className="grid gap-px border-t bg-border md:grid-cols-2 xl:grid-cols-3">
              {members.map((kind) => (
                <KindCard
                  key={kind.id}
                  kind={kind}
                  local={local.data}
                  now={now}
                  selected={selected === kind.id}
                  onHistory={() => setSelected(selected === kind.id ? null : kind.id)}
                />
              ))}
            </div>
            {shown?.group === group && <KindHistory key={shown.id} kind={shown} now={now} onClose={() => setSelected(null)} />}
          </div>
        ))}
    </section>
  );
}
