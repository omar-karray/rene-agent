"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, RefreshCw } from "lucide-react";
import { Fragment, useEffect, useId, useState } from "react";
import { useResolvedTheme } from "@/components/theme";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { api, type DataView, type GraphView, type RunView, type StepStats } from "../_lib/api";
import { QueryError } from "../_components/status";
import { CallsPanel } from "./calls-panel";
import { LiveRun } from "./live-run";

// ── data ─────────────────────────────────────────────────────────────────────────

function Tile({ label, value, hint }: { label: string; value: number; hint?: string }) {
  return (
    <div className="rounded-lg border bg-background px-4 py-3">
      <div className="text-2xl font-semibold tabular-nums">{value}</div>
      <div className="text-xs text-muted-foreground">{label}</div>
      {hint && <div className="mt-1 text-[11px] text-muted-foreground">{hint}</div>}
    </div>
  );
}

function Breakdown({ title, counts }: { title: string; counts: Record<string, number> }) {
  const rows = Object.entries(counts).sort(([, a], [, b]) => b - a);
  return (
    <div className="text-xs">
      <div className="mb-1 font-medium">{title}</div>
      <div className="flex flex-wrap gap-1.5">
        {rows.length === 0 && <span className="text-muted-foreground">nothing yet</span>}
        {rows.map(([key, n]) => (
          <Badge key={key} variant="secondary" className="font-mono text-[11px]">
            {key} {n}
          </Badge>
        ))}
      </div>
    </div>
  );
}

function DataSection({ data }: { data: DataView }) {
  return (
    <section className="space-y-3">
      <SectionTitle title="Data" blurb="What the pipeline has produced so far (counted by Postgres)" />
      <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-5">
        <Tile label="feedback" value={data.feedback} hint="collected by ingest" />
        <Tile label="read by the model" value={data.processed} hint="analyze: extract" />
        <Tile label="embedded" value={data.embedded} hint="analyze: embed (in-process)" />
        <Tile label="in a theme" value={data.in_themes} hint={`${data.themes.length} themes`} />
        <Tile label="flagged" value={data.flagged} hint="text addressed to an AI" />
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <Breakdown title="By channel" counts={data.by_channel} />
        <Breakdown title="By kind (read items)" counts={data.by_kind} />
      </div>
      <Card size="sm">
        <CardHeader>
          <CardTitle>Themes</CardTitle>
          <CardDescription>Grouped by code, named by the model. Size = feedback linked to the theme.</CardDescription>
        </CardHeader>
        <CardContent>
          {data.themes.length === 0 ? (
            <p className="text-sm text-muted-foreground">No theme yet: run `make analyze`.</p>
          ) : (
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-muted-foreground">
                <tr>
                  <th className="w-12 pb-2 font-medium">size</th>
                  <th className="pb-2 font-medium">label</th>
                  <th className="hidden pb-2 font-medium lg:table-cell">summary</th>
                </tr>
              </thead>
              <tbody>
                {data.themes.map((t) => (
                  <tr key={t.id} className="border-t align-top">
                    <td className="py-2 font-mono tabular-nums">{t.size}</td>
                    <td className="py-2 pr-4 font-medium">{t.label}</td>
                    <td className="hidden py-2 text-muted-foreground lg:table-cell">{t.summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </section>
  );
}

// ── graphs ───────────────────────────────────────────────────────────────────────

/** LangGraph's own Mermaid text, rendered in the browser (the library is loaded on this page only). */
function Diagram({ source }: { source: string }) {
  const id = `graph-${useId().replace(/[^a-zA-Z0-9]/g, "")}`;
  const [svg, setSvg] = useState<string>();
  const [error, setError] = useState<string>();
  const theme = useResolvedTheme(); // Mermaid draws fixed colours: redraw in its dark theme when the page is dark
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const mermaid = (await import("mermaid")).default;
      mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme: theme === "dark" ? "dark" : "neutral" });
      try {
        const rendered = await mermaid.render(id, source);
        if (!cancelled) setSvg(rendered.svg);
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [id, source, theme]);
  if (error) return <pre className="overflow-x-auto text-xs text-bad">{error}</pre>;
  if (!svg) return <Skeleton className="h-64" />;
  // The SVG comes from mermaid with securityLevel "strict" (sanitised), from text our own API generates.
  return <div className="flex justify-center overflow-x-auto [&_svg]:max-w-full" dangerouslySetInnerHTML={{ __html: svg }} />;
}

function GraphCard({ graph, last }: { graph: GraphView; last?: RunView }) {
  return (
    <Card size="sm">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <span className="font-mono">{graph.name}</span>
          <Badge variant="secondary" className="text-[11px]">
            {graph.nodes.length} nodes
          </Badge>
        </CardTitle>
        <CardDescription>{graph.summary}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <Diagram source={graph.mermaid} />
        <p className="text-xs text-muted-foreground">
          {last ? `Last run #${last.id}: ${highlights(last)}.` : "Never run yet."} Dashed arrows: decided at run time.
        </p>
      </CardContent>
    </Card>
  );
}

// ── runs ─────────────────────────────────────────────────────────────────────────

type Stats = Record<string, unknown>;
const num = (stats: Stats, key: string): number | undefined =>
  typeof stats[key] === "number" ? (stats[key] as number) : undefined;

/** One line per run, from the stats each graph records (ingest: per channel; analyze: per phase). */
function highlights(run: RunView): string {
  const s = run.stats;
  if (run.graph === "ingest") {
    const total = (s.total ?? {}) as Stats;
    return `${num(total, "new") ?? 0} new, ${num(total, "skipped") ?? 0} already stored, ${num(total, "failed") ?? 0} failed`;
  }
  if (run.graph === "analyze") {
    const themes = Array.isArray(s.themes) ? s.themes.length : 0;
    const parts = [
      `${num(s, "extracted") ?? 0}/${num(s, "pending") ?? 0} read`,
      `${num(s, "clusters") ?? 0} groups`,
      `${themes} new themes`,
    ];
    if (s.stopped) parts.push("stopped: model unreachable");
    return parts.join(", ");
  }
  return "";
}

function duration(seconds: number | null): string {
  if (seconds === null) return "running?";
  if (seconds < 60) return `${seconds.toFixed(1)} s`;
  return `${Math.floor(seconds / 60)} min ${Math.round(seconds % 60)} s`;
}

function StepsTable({ runId, steps }: { runId: number; steps: StepStats[] }) {
  const total = steps.reduce((sum, s) => sum + s.seconds, 0);
  const [node, setNode] = useState<string | null>(null);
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
                <div className="h-1.5 rounded bg-foreground/60" style={{ width: `${total ? (100 * s.seconds) / total : 0}%` }} />
              </div>
            </td>
            <td className="py-1 text-right tabular-nums">
              {s.llm_calls > 0 ? (
                <button
                  type="button"
                  className="font-medium underline underline-offset-2 hover:text-foreground"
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

function RunsTable({ runs }: { runs: RunView[] }) {
  const [open, setOpen] = useState<number | null>(null);
  if (runs.length === 0) return <p className="text-sm text-muted-foreground">No run yet.</p>;
  return (
    <div className="overflow-x-auto rounded-lg border bg-background">
      <table className="w-full text-sm">
        <thead className="text-left text-xs text-muted-foreground">
          <tr>
            <th className="w-8 px-3 py-2" />
            <th className="px-3 py-2 font-medium">#</th>
            <th className="px-3 py-2 font-medium">graph</th>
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
            return (
              <Fragment key={run.id}>
                <tr
                  className="cursor-pointer border-t hover:bg-muted/50"
                  onClick={() => setOpen(expanded ? null : run.id)}
                  aria-expanded={expanded}
                >
                  <td className="px-3 py-2 text-muted-foreground">
                    {expanded ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}
                  </td>
                  <td className="px-3 py-2 font-mono tabular-nums">{run.id}</td>
                  <td className="px-3 py-2 font-mono">{run.graph}</td>
                  <td className="px-3 py-2 text-xs text-muted-foreground">
                    {run.model ? `${run.provider} · ${run.model}` : "no model"}
                  </td>
                  <td className="px-3 py-2 text-xs tabular-nums">{new Date(run.started_at).toLocaleString()}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{duration(run.seconds)}</td>
                  <td className="px-3 py-2 text-xs">{highlights(run)}</td>
                </tr>
                {expanded && (
                  <tr className="border-t bg-muted/30">
                    <td />
                    <td colSpan={6} className="space-y-3 px-3 py-3">
                      {steps ? (
                        <StepsTable runId={run.id} steps={steps} />
                      ) : (
                        <p className="text-xs text-muted-foreground">
                          Recorded before per-node timing existed (TC.3): totals only.
                        </p>
                      )}
                      <details>
                        <summary className="cursor-pointer text-xs text-muted-foreground">raw stats</summary>
                        <pre className="mt-2 overflow-x-auto text-[11px]">{JSON.stringify(run.stats, null, 2)}</pre>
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

// ── page ─────────────────────────────────────────────────────────────────────────

function SectionTitle({ title, blurb }: { title: string; blurb: string }) {
  return (
    <div className="flex items-baseline gap-3">
      <h2 className="text-sm font-semibold tracking-wide uppercase">{title}</h2>
      <p className="text-xs text-muted-foreground">{blurb}</p>
    </div>
  );
}

export function GraphsAndRuns() {
  const graphs = useQuery({ queryKey: ["graphs"], queryFn: api.graphs, staleTime: Infinity });
  const runs = useQuery({ queryKey: ["runs"], queryFn: () => api.runs(), refetchInterval: 10_000 });
  const data = useQuery({ queryKey: ["data"], queryFn: api.data, refetchInterval: 10_000 });
  const lastRun = (graph: string) => runs.data?.find((r) => r.graph === graph);

  return (
    <div className="space-y-8">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">Graphs &amp; runs</h1>
        <p className="text-sm text-muted-foreground">
          The LangGraph graphs as LangGraph describes them, what each run did node by node, and what the data now
          holds. Runs and data refresh every 10 s.
        </p>
        <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
          <RefreshCw className={cn("size-3", (runs.isFetching || data.isFetching) && "animate-spin")} />
          {runs.dataUpdatedAt ? new Date(runs.dataUpdatedAt).toLocaleTimeString() : "loading"}
        </span>
      </div>

      {data.error ? <QueryError error={data.error} /> : data.data ? <DataSection data={data.data} /> : <Skeleton className="h-48" />}

      <section className="space-y-3">
        <SectionTitle title="Graphs" blurb="Drawn from the compiled graphs: the picture cannot drift from the code" />
        {graphs.error && <QueryError error={graphs.error} />}
        <div className="grid gap-3 lg:grid-cols-2">
          {graphs.data
            ? graphs.data.map((g) => <GraphCard key={g.name} graph={g} last={lastRun(g.name)} />)
            : Array.from({ length: 2 }, (_, i) => <Skeleton key={i} className="h-80" />)}
        </div>
      </section>

      <section className="space-y-3">
        <SectionTitle title="Runs" blurb="Newest first. Click a run for its steps, then a model-call count for the calls as sent and answered" />
        <LiveRun />
        {runs.error ? <QueryError error={runs.error} /> : runs.data ? <RunsTable runs={runs.data} /> : <Skeleton className="h-40" />}
      </section>
    </div>
  );
}
