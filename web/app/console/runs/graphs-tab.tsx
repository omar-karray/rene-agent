"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useId, useState } from "react";
import { useResolvedTheme } from "@/components/theme";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { api, type GraphModel, type GraphView, type ModelsView, type PromptSummary, type RunView } from "../_lib/api";
import { ModelPicker, useModels } from "../_components/model-picker";
import { PromptLink } from "../_components/prompt-link";
import { QueryError } from "../_components/status";
import { highlights } from "./run-format";
import { formatKey } from "@/lib/keys";

/** LangGraph's own Mermaid text, rendered in the browser (the library is loaded on this tab only). */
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

/** Each node that calls the model, and the prompt(s) it sends (TC.8, `api/app/console/prompt_usage.py`). */
function NodePrompts({ graph, prompts }: { graph: GraphView; prompts: PromptSummary[] }) {
  const byNode = graph.nodes
    .map((node) => ({ node, names: prompts.filter((p) => p.nodes.includes(node)).map((p) => p.name) }))
    .filter((n) => n.names.length > 0);
  if (byNode.length === 0) return null;
  return (
    <ul className="space-y-1 text-xs" aria-label="Prompts by node">
      {byNode.map(({ node, names }) => (
        <li key={node} className="flex flex-wrap items-center gap-1.5">
          <span className="w-32 shrink-0 font-mono text-muted-foreground">{node}</span>
          {names.map((name) => (
            <PromptLink key={name} name={name} />
          ))}
        </li>
      ))}
    </ul>
  );
}

function GraphCard({
  graph,
  last,
  prompts,
  model,
}: {
  graph: GraphView;
  last?: RunView;
  prompts: PromptSummary[];
  /** Its model choice and eval scores, for a graph the console chooses the model of (ADR-062). */
  model?: { graph: GraphModel; view: ModelsView };
}) {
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
        {model && <ModelPicker graph={model.graph} view={model.view} />}
        <Diagram source={graph.mermaid} />
        <NodePrompts graph={graph} prompts={prompts} />
        <p className="text-xs text-muted-foreground">
          {last ? `Last run ${formatKey("run", last.id)}: ${highlights(last)}.` : "Never run yet."} Dashed arrows: decided at run time.
        </p>
      </CardContent>
    </Card>
  );
}

/** The graphs, their prompts and models, read once for every card a page draws. */
function useGraphCards(runs: RunView[] | undefined) {
  const graphs = useQuery({ queryKey: ["graphs"], queryFn: api.graphs, staleTime: Infinity });
  // Where each prompt is used, for a node's links to its prompts; left out quietly if the API cannot say.
  const prompts = useQuery({ queryKey: ["prompts"], queryFn: api.prompts });
  // Each graph's model and its eval scores; the cards show without them if the API cannot say.
  const models = useModels();
  const modelOf = (graph: string) => {
    const choice = models.data?.graphs.find((m) => m.graph === graph);
    return choice && models.data ? { graph: choice, view: models.data } : undefined;
  };
  const card = (g: GraphView) => (
    <GraphCard
      key={g.name}
      graph={g}
      last={runs?.find((r) => r.graph === g.name)}
      prompts={prompts.data?.filter((p) => p.graph === g.name) ?? []}
      model={modelOf(g.name)}
    />
  );
  return { graphs, card };
}

const DRAWN = (
  <p className="text-xs text-muted-foreground">
    Drawn from the compiled graphs (<code className="font-mono">get_graph().draw_mermaid()</code>): the picture cannot
    drift from the code.
  </p>
);

/** Each compiled graph as LangGraph describes it: the picture cannot drift from the code. */
export function GraphsTab({ runs }: { runs: RunView[] | undefined }) {
  const { graphs, card } = useGraphCards(runs);
  return (
    <section className="space-y-3">
      {DRAWN}
      {graphs.error && <QueryError error={graphs.error} />}
      <div className="grid gap-3 lg:grid-cols-2">
        {graphs.data ? graphs.data.map(card) : Array.from({ length: 2 }, (_, i) => <Skeleton key={i} className="h-80" />)}
      </div>
    </section>
  );
}

/** One graph's card, on its stage page (TC.23): the same card as in the Graphs tab. */
export function GraphTab({ name, runs }: { name: string; runs: RunView[] | undefined }) {
  const { graphs, card } = useGraphCards(runs);
  const graph = graphs.data?.find((g) => g.name === name);
  return (
    <section className="space-y-3">
      {DRAWN}
      {graphs.error && <QueryError error={graphs.error} />}
      {graph ? (
        card(graph)
      ) : graphs.data ? (
        <p className="text-sm text-muted-foreground">The API lists no graph named {name}.</p>
      ) : (
        <Skeleton className="h-80" />
      )}
    </section>
  );
}
