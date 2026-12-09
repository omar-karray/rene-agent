"use client";

import { memo, useMemo, type KeyboardEvent } from "react";
import type { TraceEvent } from "@/lib/run-trace";
import { cn } from "@/lib/utils";
import { END, edgeKey, type GraphLayout, type LayoutEdge, type LayoutNode, type Pt } from "./graph-layouts";
import { liveGraph, loopLines, nodeLines, nodeSummary, type CallTone, type GraphLive, type NodeLive, type Words } from "./live-graph";

/*
 * The live graph (TC.12): the run's graph drawn in the system film's language (docs/site/src/components/system-film),
 * driven by the trace's events only. Each step is a sphere with its code name under it, the film's node; René's
 * violet marks the steps that call the model, neutral grey the steps of code alone. The steps done carry their time,
 * the running one is lit and breathes, the edges taken are drawn darker, a loop says how far its items are, and each
 * model call sends a pulse from its step (amber on a retry, red when it failed). The run's token sits at the centre
 * of the step at work and glides along the edge to the next one, like the film's. With reduced motion nothing moves:
 * no pulse, no breathing, no glide; the call counter under the step tells the same.
 * Clicking a step filters the log below to its lines.
 */

// ── the film's sphere, in the console's colours ─────────────────────────────────────────────────────
// Graph nodes are spheres (the owner, 2026-12-05): a step is a point the run passes through, not a box. Drawn as the
// docs' system film draws them (docs/site/src/components/system-film/scenes.ts, `sphere`), redrawn rather than
// imported so the web app and the docs site never build against each other: an opaque disc in the kind's face, its
// lower half a shade deeper, and the front arc of its equator, an ellipse of the isometric ground's proportions
// (S / C). Centred on the step's point: the edges, drawn between step points, meet it on its equator.

const C = 0.8660254;
const S = 0.5;
const ORB = 14; // the sphere's radius

const points = (list: readonly Pt[]) => list.map(([x, y]) => `${Math.round(x * 10) / 10},${Math.round(y * 10) / 10}`).join(" ");

/** A sphere of radius r centred on (x, y): `face` colours the disc and its outline, `shade` its lower half. */
function Sphere({ x, y, r, face, shade }: { x: number; y: number; r: number; face: string; shade: string }) {
  const ry = Math.round(r * (S / C) * 10) / 10;
  const [left, right] = [`${x - r},${y}`, `${x + r},${y}`];
  return (
    <g className={face} strokeWidth={1.1}>
      <circle cx={x} cy={y} r={r} />
      <path d={`M ${left} A ${r} ${r} 0 0 0 ${right} A ${r} ${ry} 0 0 1 ${left} Z`} className={shade} fillOpacity={0.14} stroke="none" />
      <path d={`M ${left} A ${r} ${ry} 0 0 0 ${right}`} fill="none" strokeOpacity={0.55} strokeWidth={1} />
    </g>
  );
}

// ── colours: the console's tokens (globals.css), violet for the model only ─────────────────────────

const KIND = {
  model: { face: "fill-ai-muted stroke-ai", shade: "fill-ai", lit: "fill-ai stroke-ai" },
  code: { face: "fill-muted stroke-muted-foreground", shade: "fill-muted-foreground", lit: "fill-foreground stroke-foreground" },
  failed: { face: "fill-bad-subtle stroke-bad-dot", shade: "fill-bad-dot", lit: "fill-bad-dot stroke-bad-dot" },
} as const;

const TONE_FILL: Record<NonNullable<Words["tone"]>, string> = {
  model: "fill-ai",
  warn: "fill-warn",
  bad: "fill-bad",
  ok: "fill-ok",
  strong: "fill-foreground",
};

const PULSE: Record<CallTone, string> = { ok: "stroke-ai", retry: "stroke-warn-dot", failed: "stroke-bad-dot" };

/** Words drawn over the edges: a halo in the panel's colour keeps them readable where a line passes under. */
const HALO = "[paint-order:stroke] stroke-background stroke-[3px] [stroke-linejoin:round]";

function Line({ x, y, words, anchor, className }: { x: number; y: number; words: Words[]; anchor: "middle" | "end"; className?: string }) {
  if (words.length === 0) return null;
  return (
    <text x={x} y={y} textAnchor={anchor} className={cn("fill-muted-foreground text-[10px]", HALO, className)}>
      {words.map((w, i) => (
        <tspan key={i} className={w.tone && TONE_FILL[w.tone]}>
          {w.text}
        </tspan>
      ))}
    </text>
  );
}

// ── edges ───────────────────────────────────────────────────────────────────────────────────────────

function edgePoints(edge: LayoutEdge, at: (id: string) => Pt): Pt[] {
  const last = edge.to === END ? edge.end : at(edge.to);
  return [at(edge.from), ...edge.via, ...(last ? [last] : [])];
}

/** A loop's arc: a quadratic curve whose control point is the loop's one bend. */
const curve = ([a, b, c]: Pt[]): string => `M ${points([a])} Q ${points([b])} ${points([c])}`;

/** A small chevron where an edge reaches its target, for a loop, whose direction a straight rail does not tell. */
function arrowHead(list: Pt[], back: number): string {
  const [x1, y1] = list[list.length - 2];
  const [x2, y2] = list[list.length - 1];
  const length = Math.hypot(x2 - x1, y2 - y1) || 1;
  const [ux, uy] = [(x2 - x1) / length, (y2 - y1) / length];
  const [tx, ty] = [x2 - ux * back, y2 - uy * back];
  const wing = (sign: number): Pt => [tx - ux * 6 + sign * uy * 4, ty - uy * 6 - sign * ux * 4];
  return points([wing(1), [tx, ty], wing(-1)]);
}

function Edge({ edge, live, at }: { edge: LayoutEdge; live: GraphLive; at: (id: string) => Pt }) {
  const key = edgeKey(edge.from, edge.to);
  const taken = (live.edges[key]?.taken ?? 0) > 0;
  // A conditional exit is drawn only once the run took it: the normal way out is the last step's.
  if (edge.to === END && edge.conditional && !taken) return null;
  const list = edgePoints(edge, at);
  const stroke = taken ? "stroke-foreground/70" : "stroke-muted-foreground/40";
  return (
    <g className="fill-none" strokeLinecap="round" strokeLinejoin="round">
      <path
        d={edge.label && list.length === 3 ? curve(list) : `M ${points(list).replaceAll(" ", " L ")}`}
        className={cn(stroke, live.current === key && "live-graph-flow")}
        strokeWidth={taken ? 1.5 : 1.2}
        strokeDasharray={edge.conditional && live.current !== key ? "4 3" : undefined}
      />
      {edge.label && <polyline points={arrowHead(list, 20)} className={stroke} strokeWidth={1.3} />}
      {edge.end && (
        <>
          <circle cx={edge.end[0]} cy={edge.end[1]} r={5} className={cn("fill-background", stroke)} strokeWidth={1.3} />
          {taken && <circle cx={edge.end[0]} cy={edge.end[1]} r={2.2} className="fill-foreground" />}
        </>
      )}
    </g>
  );
}

// ── steps ───────────────────────────────────────────────────────────────────────────────────────────

function Step({
  node,
  live,
  layoutNode,
  now,
  itemsElsewhere,
  selected,
  onSelect,
}: {
  node: NodeLive;
  live: GraphLive;
  layoutNode: LayoutNode;
  now: number;
  itemsElsewhere: boolean;
  selected: boolean;
  onSelect: (id: string) => void;
}) {
  const { x, y, model } = layoutNode;
  const failed = node.state === "failed";
  const kind = KIND[failed ? "failed" : model ? "model" : "code"];
  const quiet = node.state === "waiting" || node.state === "skipped";
  const lines = nodeLines(node, live, now, itemsElsewhere);
  const below = layoutNode.label === "below";
  const [lx, ly] = below ? [x, y + ORB + 18] : [x - ORB - 20, y - 2];
  const anchor = below ? "middle" : "end";
  const summary = nodeSummary(node, model);
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onSelect(node.id);
    }
  };
  return (
    <g
      role="button"
      tabIndex={0}
      aria-pressed={selected}
      aria-label={`${summary}. Filter the log to this step`}
      onClick={() => onSelect(node.id)}
      onKeyDown={onKey}
      className="group cursor-pointer outline-none"
    >
      <title>{summary}</title>
      {/* The selection, and the keyboard's focus: a dashed ring around the sphere. */}
      <circle
        cx={x}
        cy={y}
        r={ORB + 8}
        className={cn("fill-none stroke-foreground/60 opacity-0 group-focus-visible:opacity-100", selected && "opacity-100")}
        strokeDasharray="3 3"
      />
      {/* An opaque disc first: a pale sphere (waiting, not reached) never lets an edge show through it. */}
      <circle cx={x} cy={y} r={ORB} className="fill-background" />
      <g className={cn(quiet && "opacity-45", node.state === "skipped" && "opacity-25")}>
        <Sphere x={x} y={y} r={ORB} face={kind.face} shade={kind.shade} />
      </g>
      {/* Lit: the sphere tinted and a ring around it, breathing together while the step runs. */}
      {(node.state === "running" || failed) && (
        <g className={cn(kind.lit, node.state === "running" && "live-graph-breathe")}>
          <circle cx={x} cy={y} r={ORB} fillOpacity={0.3} strokeWidth={2} />
          <circle cx={x} cy={y} r={ORB + 4.5} fill="none" strokeOpacity={0.8} strokeWidth={1.75} />
        </g>
      )}
      {/* One pulse per model call, a ripple of the sphere's equator: keyed by the call, so each new call draws it
          again (hidden with reduced motion). */}
      {node.lastCall && node.state === "running" && (
        <ellipse
          key={node.lastCall.key}
          cx={x}
          cy={y}
          rx={ORB}
          ry={ORB * (S / C)}
          className={cn("live-graph-call fill-none motion-reduce:hidden", PULSE[node.lastCall.tone])}
          strokeWidth={2}
        />
      )}
      {/* Room to click: the sphere and its words. */}
      <rect x={below ? x - 60 : x - 160} y={y - 20} width={below ? 120 : 160 + 2 * ORB} height={below ? 82 : 34} className="fill-transparent" />
      <text
        x={lx}
        y={ly}
        textAnchor={anchor}
        className={cn("text-[11px]", HALO, quiet ? "fill-muted-foreground" : "fill-foreground", selected && "font-semibold")}
      >
        {node.id}
      </text>
      {lines.map((words, i) => (
        <Line key={i} x={lx} y={ly + 13 * (i + 1)} words={words} anchor={anchor} />
      ))}
    </g>
  );
}

// ── the view ────────────────────────────────────────────────────────────────────────────────────────

/** The run's token: a dot at the centre of the step at work, gliding along the edge to the next one (CSS
 * transition), or into the exit ring. */
function Token({ live, at, layout }: { live: GraphLive; at: (id: string) => Pt; layout: GraphLayout }) {
  const { token } = live;
  if (token === null) return null;
  const exit = "exit" in token ? layout.edges.find((e) => edgeKey(e.from, e.to) === token.exit)?.end : null;
  const [x, y] = exit ?? at("node" in token ? token.node : "");
  return (
    <circle
      r={exit ? 3 : 4.5}
      cx={0}
      cy={0}
      style={{ transform: `translate(${x}px, ${y}px)` }}
      className={cn(
        "stroke-background transition-transform duration-500 ease-out motion-reduce:transition-none",
        live.end === "error" ? "fill-bad-dot" : "fill-foreground",
      )}
      strokeWidth={2}
    />
  );
}

export const LiveGraph = memo(function LiveGraph({
  layout,
  events,
  now,
  selected,
  onSelect,
}: {
  layout: GraphLayout;
  events: readonly TraceEvent[];
  /** The run's clock, for a running step's time and a loop's pace. */
  now: number;
  selected: string | null;
  onSelect: (node: string) => void;
}) {
  const live = useMemo(() => liveGraph(events, layout), [events, layout]);
  const at = useMemo(() => {
    const byId = new Map(layout.nodes.map((n) => [n.id, [n.x, n.y] as Pt]));
    return (id: string): Pt => byId.get(id) ?? [0, 0];
  }, [layout]);
  const loops = layout.edges.filter((e) => e.label !== null);
  const toldOnLoop = new Set(loops.flatMap((e) => [e.from, e.to]));
  return (
    <div className="scroll-thin overflow-x-auto rounded-md border bg-background">
      <svg
        viewBox={`0 0 ${layout.width} ${layout.height}`}
        className="block h-auto w-full min-w-[760px] font-mono tabular-nums"
        role="group"
        aria-label="The run's graph: click a step to filter the log"
      >
        {layout.edges.map((edge) => (
          <Edge key={edgeKey(edge.from, edge.to)} edge={edge} live={live} at={at} />
        ))}
        {loops.map((edge) => {
          const lines = loopLines(edge, live, now);
          const [x, y] = edge.label ?? [0, 0];
          return lines?.map((words, i) => <Line key={`${edgeKey(edge.from, edge.to)}-${i}`} x={x} y={y - 13 * (lines.length - 1 - i)} words={words} anchor="middle" />);
        })}
        {layout.nodes.map((n) => {
          const node = live.nodes[n.id];
          return node ? (
            <Step
              key={n.id}
              node={node}
              live={live}
              layoutNode={n}
              now={now}
              itemsElsewhere={toldOnLoop.has(n.id)}
              selected={selected === n.id}
              onSelect={onSelect}
            />
          ) : null;
        })}
        <Token live={live} at={at} layout={layout} />
      </svg>
    </div>
  );
});
