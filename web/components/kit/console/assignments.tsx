import type { ReactNode } from "react";
import { ASSIGNMENTS as W } from "./words";

/*
 * Settings → Assignments, the kit's part (ADR-121): one row per graph of the host, what it does and what it needs from
 * a model (what the model's verification must have passed), beside the host's model picker and what the host says
 * under it. The host reads its graphs from its API and words them (`describe`); the kit knows no graph by name.
 */

/** A graph as the assignment table needs it: its id, its needs, and the models it may not take (catalog id → why). */
export type AssignedGraph = {
  graph: string;
  /** It needs a model that passed the tool steps of its verification; absent from an API older than the catalog. */
  tools?: boolean;
  /** It needs a model that passed the JSON step. */
  json_schema?: boolean;
  /** Catalog id (`provider/model`) → why this graph cannot take it; the picker greys those. */
  blocked?: Record<string, string>;
};

/** How the host names a graph and says what it does. */
export type GraphWords = { name: string; does: string };

export function AssignmentTable<G extends AssignedGraph>({
  graphs,
  describe,
  picker,
  details,
}: {
  graphs: readonly G[];
  describe: (graph: G) => GraphWords;
  /** The host's model picker for the graph (its chip, its scores). */
  picker: (graph: G) => ReactNode;
  /** What the host says under the picker (where the choice comes from, the last run). */
  details?: (graph: G) => ReactNode;
}) {
  return (
    <ul className="divide-y rounded-xl border bg-background">
      {graphs.map((graph) => {
        const words = describe(graph);
        return (
          <li key={graph.graph} className="grid gap-2 p-4 md:grid-cols-[14rem_1fr]">
            <div className="space-y-0.5">
              <p className="font-medium">
                {words.name} <span className="font-mono text-xs text-muted-foreground">{graph.graph}</span>
              </p>
              <p className="text-xs text-muted-foreground">{words.does}</p>
              <Needs graph={graph} />
            </div>
            <div className="min-w-0 space-y-1">
              {picker(graph)}
              {details?.(graph)}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

/** What a graph needs from a model: what its verification must have passed (ADR-121). */
function Needs({ graph }: { graph: AssignedGraph }) {
  if (graph.tools === undefined && graph.json_schema === undefined) return null; // an API older than the catalog
  const needs = [graph.tools && W.tools, graph.json_schema && W.json].filter((n): n is string => !!n);
  const blocked = Object.keys(graph.blocked ?? {}).length;
  return <p className="text-[11px] text-muted-foreground">{W.needs(needs, blocked)}</p>;
}
