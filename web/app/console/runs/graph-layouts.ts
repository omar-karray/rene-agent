/**
 * Hand layouts of the pipeline graphs for the live graph view (TC.12): where each step sits and how each edge runs,
 * drawn once by hand so the picture never jumps while a run goes (no auto-layout, no graph library).
 *
 * The data lives in `graph-layouts.json`, beside this module, so the API's tests can read it too:
 * `api/tests/console/test_graph_layouts.py` fails when a layout and its graph drift apart (a node without a position, a
 * position or an edge the graph does not have, a model step not marked as one). This module gives the JSON its
 * types and checks the few values the type system cannot see in a JSON import.
 *
 * Coordinates are in the SVG's own units (`width` × `height`, about the console's width in pixels, so the text is
 * drawn near its real size). `__end__` is LangGraph's end marker: an exit edge carries the point its end ring sits
 * at (`end`). LangGraph's `__start__` edges are not drawn: the first step lights up when the run starts.
 */
import data from "./graph-layouts.json";

export type Pt = readonly [x: number, y: number];
export const END = "__end__";

export type LayoutNode = {
  id: string;
  x: number;
  y: number;
  /** The step calls the model (René's violet); otherwise code alone (neutral grey). */
  model: boolean;
  /** Where its words go: under the tile (default) or on its left (a column of steps side by side). */
  label: "below" | "left";
};

export type LayoutEdge = {
  from: string;
  /** A node id, or `END`. */
  to: string;
  /** Decided at run time by a routing function: dashed, as on the Graphs tab. */
  conditional: boolean;
  /** Bends between the two ends, in order. */
  via: readonly Pt[];
  /** An exit (`to` is `END`): where its end ring is drawn. */
  end: Pt | null;
  /** A loop's words (items done of the total, pace, time left): where they are centred. */
  label: Pt | null;
};

export type GraphLayout = { width: number; height: number; nodes: readonly LayoutNode[]; edges: readonly LayoutEdge[] };

type RawNode = { id: string; x: number; y: number; model?: boolean; label?: string };
type RawEdge = { from: string; to: string; conditional?: boolean; via?: number[][]; end?: number[]; label?: number[] };
type RawLayout = { width: number; height: number; nodes: RawNode[]; edges: RawEdge[] };

function pt(raw: number[], where: string): Pt {
  if (raw.length !== 2) throw new Error(`graph-layouts.json: ${where} is not a point [x, y]`);
  return [raw[0], raw[1]];
}

function parse(name: string, raw: RawLayout): GraphLayout {
  const nodes = raw.nodes.map((n): LayoutNode => {
    if (n.label !== undefined && n.label !== "below" && n.label !== "left") {
      throw new Error(`graph-layouts.json: ${name}.${n.id} has an unknown label place « ${n.label} »`);
    }
    return { id: n.id, x: n.x, y: n.y, model: n.model ?? false, label: n.label ?? "below" };
  });
  const edges = raw.edges.map((e): LayoutEdge => {
    const where = `${name} ${e.from} → ${e.to}`;
    return {
      from: e.from,
      to: e.to,
      conditional: e.conditional ?? false,
      via: (e.via ?? []).map((p) => pt(p, where)),
      end: e.end ? pt(e.end, where) : null,
      label: e.label ? pt(e.label, where) : null,
    };
  });
  return { width: raw.width, height: raw.height, nodes, edges };
}

const RAW: Record<string, RawLayout> = data;

/** The graphs drawn as a graph; any other run (stories, seed, reset…) keeps the step rows. */
export const LAYOUTS: Readonly<Record<string, GraphLayout>> = Object.fromEntries(
  Object.entries(RAW).map(([name, raw]) => [name, parse(name, raw)]),
);

export const layoutOf = (graph: string | null): GraphLayout | null => (graph !== null && LAYOUTS[graph]) || null;

export const edgeKey = (from: string, to: string): string => `${from}→${to}`;
