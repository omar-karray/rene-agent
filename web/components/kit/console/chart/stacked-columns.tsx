"use client";

import { useState, type ReactNode } from "react";
import { AXIS, niceTicks, placeLabels, stackParts, wrapLabel } from "./chart-model";

/*
 * The console kit's stacked columns (dataviz « several wholes on one shared axis → stacked bar chart »; FigCraft
 * « Chart / Stacked column »): one column per whole, its parts stacked from the baseline in a fixed order, heights by
 * share, on one 0–100 % axis. 24 px wide, 2 px of surface between parts, the top part's end rounded 4 px. Each part is
 * named beside it with its count and word (« 91 pass »), so a status never rests on colour alone; labels too close are
 * pushed apart, never stacked over each other. Under each column, its identity: a swatch and a name, a muted line.
 * Hover or focus on a column shows its tooltip.
 */

export type StackKind = { key: string; color: string };
export type StackWhole = { key: string; name: string; color: string; sub?: string; values: Record<string, number> };

const COL = 24;
const LABEL = 76; // the labels beside a column (« 18 partial »)
const SLOT = COL + 8 + LABEL + 12; // 120 px a whole: two wholes and the axis hold in 280 px
const TOP = 8;

export function StackedColumns({
  wholes,
  kinds,
  label,
  partLabel,
  tooltip,
  plot = 160,
}: {
  wholes: readonly StackWhole[];
  /** The parts' kinds, bottom first (pass, partial, fail), each its colour. */
  kinds: readonly StackKind[];
  label: string;
  /** A part's words beside it (« 91 pass »). */
  partLabel: (kind: string, value: number) => string;
  tooltip: (w: StackWhole) => ReactNode;
  plot?: number;
}) {
  const [hot, setHot] = useState<number | null>(null);
  const width = AXIS + wholes.length * SLOT;
  const height = TOP + plot + 8 + 2 * 13 + 4;
  const y = (share: number) => TOP + plot - share * plot;
  const ticks = niceTicks(100, [0, 100]);
  return (
    <div className="relative w-fit" role="figure" aria-label={label}>
      <svg width={width} height={height} className="block overflow-visible text-[11px]">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={AXIS} x2={width} y1={y(t / 100)} y2={y(t / 100)} className={t === 0 ? "stroke-input" : "stroke-border"} strokeWidth={1} shapeRendering="crispEdges" />
            <text x={AXIS - 6} y={y(t / 100)} dy="0.32em" textAnchor="end" className="fill-muted-foreground font-mono tabular-nums">
              {t}%
            </text>
          </g>
        ))}
        {wholes.map((w, i) => {
          const x = AXIS + 12 + i * SLOT;
          const parts = stackParts(
            kinds.map((k) => ({ key: k.key, value: w.values[k.key] ?? 0 })),
            plot,
          );
          const centres = placeLabels(
            [...parts].reverse().map((p) => TOP + p.y + p.height / 2),
            13,
            TOP,
            TOP + plot,
          ).reverse();
          const name = wrapLabel(w.name, Math.floor((SLOT - 26) / 6.7), 1)[0] ?? ""; // Plex Mono at 11 px: about 6.7 px a character
          return (
            <g
              key={w.key}
              tabIndex={0}
              role="img"
              aria-label={`${w.name}: ${parts.map((p) => partLabel(p.key, p.value)).join(", ")}`}
              onPointerEnter={() => setHot(i)}
              onPointerLeave={() => setHot((h) => (h === i ? null : h))}
              onFocus={() => setHot(i)}
              onBlur={() => setHot((h) => (h === i ? null : h))}
              className="outline-none"
            >
              <rect x={x - 8} y={0} width={SLOT - 8} height={TOP + plot} className={hot === i ? "fill-muted/60" : "fill-transparent"} />
              {parts.map((p, pi) => {
                const color = kinds.find((k) => k.key === p.key)?.color;
                const top = TOP + p.y;
                const r = p.top ? Math.min(4, p.height) : 0;
                const d = `M${x},${top + p.height} V${top + r} Q${x},${top} ${x + r},${top} H${x + COL - r} Q${x + COL},${top} ${x + COL},${top + r} V${top + p.height} Z`;
                return (
                  <g key={p.key}>
                    <path d={d} style={{ fill: color }} data-part={p.key} />
                    <text x={x + COL + 8} y={centres[pi]} dy="0.32em" className="fill-foreground tabular-nums">
                      {partLabel(p.key, p.value)}
                    </text>
                  </g>
                );
              })}
              <rect x={x} y={TOP + plot + 8} width={10} height={10} rx={2} style={{ fill: w.color }} />
              <text x={x + 14} y={TOP + plot + 8 + 9} className="fill-foreground font-mono">
                {name}
                <title>{w.name}</title>
              </text>
              {w.sub && (
                <text x={x} y={TOP + plot + 8 + 9 + 14} className="fill-muted-foreground">
                  {w.sub}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      {hot !== null && wholes[hot] && (
        <div className="pointer-events-none absolute z-10" style={{ left: AXIS + 12 + hot * SLOT + COL + 8, top: TOP }}>
          {tooltip(wholes[hot])}
        </div>
      )}
    </div>
  );
}
