"use client";

import { useState, type ReactNode } from "react";
import { AXIS, barLayout, chartForm, columnLayout, niceTicks, wrapLabel, type ChartForm } from "./chart-model";
import { useWidth } from "./chart-parts";
import { CHART } from "./words";

/*
 * The console kit's category chart (dataviz: form first; FigCraft « Chart / Column group », « Chart / Bar group »):
 * one value per series and category, grouped. Columns while each category has room for its name under it, bars past
 * twelve categories or when the room is short (long names read on one line at the left, never cut to ellipses).
 *
 * Marks: ≤ 24 px thick (20 px for two or more series), 4 px rounded at the data end, square at the baseline, 2 px
 * apart; one axis, its grid solid hairlines; a value at each column's cap while columns are wide enough and few
 * (bars: at each tip), in the text inks; an absent value (that series has none in that category) is an en dash at the
 * baseline, never a zero. Hover or focus on a category washes its band and shows one tooltip with every series; a
 * click on a column picks it. Drawn in SVG from the data (a static render draws every mark), the width measured.
 */

export type Series = { key: string; label: string; color: string };
export type Category = { key: string; label: string; values: Record<string, number | null | undefined> };

const TOP = 16; // room above the tallest column for its cap label
const MAX_BAND = 160;
const LINE = 13; // a name's line under a column

export function ColumnChart({
  categories,
  series,
  label,
  domain,
  format,
  tick = (v) => String(v),
  tooltip,
  onPick,
  form,
  lang,
  plot = 180,
}: {
  categories: readonly Category[];
  series: readonly Series[];
  /** What the chart shows, for a screen reader (the table view lists the values). */
  label: string;
  /** A fixed value domain (a rate: [0, 100]); else from zero to the largest value. */
  domain?: readonly [number, number];
  /** A value at a cap or a tip (« 82% », « 17.0 »). */
  format: (v: number) => string;
  /** A tick on the value axis (« 20 s »). */
  tick?: (v: number) => string;
  tooltip: (c: Category) => ReactNode;
  onPick?: (c: Category, series: string) => void;
  form?: ChartForm;
  /** The categories' language (French area names). */
  lang?: string;
  /** The plot's height, columns. */
  plot?: number;
}) {
  const [ref, measured] = useWidth<HTMLDivElement>();
  const [hot, setHot] = useState<number | null>(null);
  const shape = chartForm({ count: categories.length, width: measured, form });
  const room = measured || 720;
  // columns never spread past 160 px a category: two groups stay together, not at the card's two ends
  const width = shape === "columns" ? Math.min(room, AXIS + categories.length * MAX_BAND) : room;
  const max = Math.max(0, ...categories.flatMap((c) => series.map((s) => c.values[s.key] ?? 0)));
  const ticks = niceTicks(max, domain);
  const top = ticks[ticks.length - 1] || 1;
  const pick = (c: Category, key?: string) => onPick?.(c, key ?? series.find((s) => c.values[s.key] != null)?.key ?? series[0]?.key);
  const hit = (i: number, c: Category) => ({
    tabIndex: 0,
    role: onPick ? "button" : "img",
    "aria-label": `${c.label}: ${series.map((s) => `${s.label} ${c.values[s.key] == null ? CHART.absent : format(c.values[s.key] as number)}`).join(", ")}`,
    onPointerEnter: () => setHot(i),
    onPointerLeave: () => setHot((h) => (h === i ? null : h)),
    onFocus: () => setHot(i),
    onBlur: () => setHot((h) => (h === i ? null : h)),
    onKeyDown: (e: React.KeyboardEvent) => {
      if (onPick && (e.key === "Enter" || e.key === " ")) {
        e.preventDefault();
        pick(c);
      }
    },
    className: "outline-none",
  });
  const rounded = (x: number, y: number, w: number, h: number, end: "top" | "right") => {
    const r = Math.min(4, end === "top" ? h : w, w / 2);
    if (h <= 0 || w <= 0) return "";
    return end === "top"
      ? `M${x},${y + h} V${y + r} Q${x},${y} ${x + r},${y} H${x + w - r} Q${x + w},${y} ${x + w},${y + r} V${y + h} Z`
      : `M${x},${y} H${x + w - r} Q${x + w},${y} ${x + w},${y + r} V${y + h - r} Q${x + w},${y + h} ${x + w - r},${y + h} H${x} Z`;
  };

  let svg: ReactNode;
  let tipAt: { left: number; top: number } | null = null;
  if (shape === "columns") {
    const L = columnLayout({ width, count: categories.length, series: series.length });
    const chars = Math.max(6, Math.floor((L.band - 8) / 5.6)); // Plex Sans at 11 px: about 5.6 px a character
    const names = categories.map((c) => wrapLabel(c.label, chars, 3));
    const lines = Math.max(1, ...names.map((n) => n.length));
    const height = TOP + plot + 8 + lines * LINE + 4;
    const y = (v: number) => TOP + plot - (v / top) * plot;
    const caps = L.bar >= 16 && categories.length * series.length <= 24;
    if (hot !== null) tipAt = { left: AXIS + hot * L.band + L.band / 2, top: TOP };
    svg = (
      <svg width={width} height={height} className="block overflow-visible text-[11px]">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={AXIS} x2={width} y1={y(t)} y2={y(t)} className={t === 0 ? "stroke-input" : "stroke-border"} strokeWidth={1} shapeRendering="crispEdges" />
            <text x={AXIS - 6} y={y(t)} dy="0.32em" textAnchor="end" className="fill-muted-foreground font-mono tabular-nums">
              {tick(t)}
            </text>
          </g>
        ))}
        {categories.map((c, i) => (
          <g key={c.key} {...hit(i, c)}>
            <rect x={AXIS + i * L.band} y={0} width={L.band} height={TOP + plot} className={hot === i ? "fill-muted/60" : "fill-transparent"} />
            {series.map((s, si) => {
              const v = c.values[s.key];
              const x = L.x(i, si);
              if (v == null)
                return (
                  <text key={s.key} x={x + L.bar / 2} y={TOP + plot - 4} textAnchor="middle" className="fill-muted-foreground" data-absent>
                    —<title>{`${s.label}: ${CHART.absent}`}</title>
                  </text>
                );
              return (
                <g key={s.key} onClick={onPick ? () => pick(c, s.key) : undefined} className={onPick ? "cursor-pointer" : undefined}>
                  <path d={rounded(x, y(v), L.bar, TOP + plot - y(v), "top")} style={{ fill: s.color }} data-series={s.key} />
                  {caps && (
                    <text x={x + L.bar / 2} y={y(v) - 4} textAnchor="middle" className="fill-muted-foreground font-mono tabular-nums">
                      {format(v)}
                    </text>
                  )}
                </g>
              );
            })}
            {names[i].map((line, li) => (
              <text key={li} x={AXIS + i * L.band + L.band / 2} y={TOP + plot + 8 + (li + 1) * LINE - 3} textAnchor="middle" className="fill-foreground" lang={lang}>
                {line}
                {li === 0 && <title>{c.label}</title>}
              </text>
            ))}
          </g>
        ))}
      </svg>
    );
  } else {
    const B = barLayout({ width, count: categories.length, series: series.length });
    const plotW = width - B.names - 48;
    const x = (v: number) => B.names + (v / top) * plotW;
    const chars = Math.max(8, Math.floor((B.names - 12) / 5.6));
    const height = B.height + 20;
    if (hot !== null) tipAt = { left: B.names + plotW / 2, top: hot * B.row + B.row };
    svg = (
      <svg width={width} height={height} className="block overflow-visible text-[11px]">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={x(t)} x2={x(t)} y1={0} y2={B.height} className={t === 0 ? "stroke-input" : "stroke-border"} strokeWidth={1} shapeRendering="crispEdges" />
            <text x={x(t)} y={B.height + 14} textAnchor="middle" className="fill-muted-foreground font-mono tabular-nums">
              {tick(t)}
            </text>
          </g>
        ))}
        {categories.map((c, i) => {
          const name = wrapLabel(c.label, chars, 2);
          return (
            <g key={c.key} {...hit(i, c)}>
              <rect x={0} y={i * B.row} width={width} height={B.row} className={hot === i ? "fill-muted/60" : "fill-transparent"} />
              {name.map((line, li) => (
                <text key={li} x={B.names - 10} y={i * B.row + B.row / 2 + (li - (name.length - 1) / 2) * LINE} dy="0.32em" textAnchor="end" className="fill-foreground" lang={lang}>
                  {line}
                  {li === 0 && <title>{c.label}</title>}
                </text>
              ))}
              {series.map((s, si) => {
                const v = c.values[s.key];
                const yy = B.y(i, si);
                if (v == null)
                  return (
                    <text key={s.key} x={B.names + 4} y={yy + B.bar / 2} dy="0.32em" className="fill-muted-foreground" data-absent>
                      —<title>{`${s.label}: ${CHART.absent}`}</title>
                    </text>
                  );
                return (
                  <g key={s.key} onClick={onPick ? () => pick(c, s.key) : undefined} className={onPick ? "cursor-pointer" : undefined}>
                    <path d={rounded(B.names, yy, x(v) - B.names, B.bar, "right")} style={{ fill: s.color }} data-series={s.key} />
                    <text x={x(v) + 6} y={yy + B.bar / 2} dy="0.32em" className="fill-muted-foreground font-mono tabular-nums">
                      {format(v)}
                    </text>
                  </g>
                );
              })}
            </g>
          );
        })}
      </svg>
    );
  }
  return (
    <div ref={ref} className="relative w-full" role="figure" aria-label={label} data-form={shape}>
      {svg}
      {hot !== null && tipAt && categories[hot] && (
        <div
          className="pointer-events-none absolute z-10"
          style={{ left: Math.max(0, Math.min(tipAt.left + 12, width - 320)), top: tipAt.top }}
        >
          {tooltip(categories[hot])}
        </div>
      )}
    </div>
  );
}
