"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { CHART } from "./words";

/*
 * The console kit's chart pieces (dataviz method; FigCraft « AI Agents — Design System », page « Charts »): the card a
 * chart sits in with its chart / table switch, the legend, the tooltip, the table view, a swatch. Project-neutral:
 * colours come in as CSS values (a token, `var(--model-1)`); text always wears the text inks, never a series colour.
 * The tooltip sits on the theme's popover tokens: light in light, dark in dark.
 */

/** A series' mark beside its name: a 10 px square (columns, bars, stacks) or a 12 × 2 px line key (lines, tooltips). */
export function Swatch({ color, shape = "rect", className }: { color: string; shape?: "rect" | "line"; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn("inline-block shrink-0", shape === "rect" ? "size-2.5 rounded-sm" : "h-0.5 w-3 rounded-full", className)}
      style={{ background: color }}
    />
  );
}

export type LegendItem = { key: string; label: ReactNode; color: string; note?: ReactNode; shape?: "rect" | "line" };

/** The legend for two or more series: each mark, its name, a muted note (« 115 judged »). */
export function ChartLegend({ items, label, className }: { items: readonly LegendItem[]; label: string; className?: string }) {
  return (
    <ul aria-label={label} className={cn("flex flex-wrap items-center gap-x-4 gap-y-1 text-xs", className)}>
      {items.map((i) => (
        <li key={i.key} className="flex min-w-0 items-center gap-1.5">
          <Swatch color={i.color} shape={i.shape} />
          <span className="truncate">{i.label}</span>
          {i.note && <span className="text-muted-foreground tabular-nums">{i.note}</span>}
        </li>
      ))}
    </ul>
  );
}

export type TooltipRow = { key: string; color?: string; value: ReactNode; label: ReactNode; note?: ReactNode };

/** One tooltip, every series: the category, then per series a line key, the value first and strong, the name after
 * and muted; a muted footer (« click for… »). On the popover tokens. */
export function ChartTooltip({ title, lang, rows, footer }: { title: ReactNode; lang?: string; rows: readonly TooltipRow[]; footer?: ReactNode }) {
  return (
    <div role="tooltip" className="max-w-80 space-y-1 rounded-md border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-md">
      <p className="font-medium" lang={lang}>
        {title}
      </p>
      {rows.map((r) => (
        <div key={r.key} className="flex items-baseline gap-2">
          {r.color ? <Swatch color={r.color} shape="line" className="translate-y-[-3px]" /> : <span className="w-3 shrink-0" />}
          <span className="font-medium tabular-nums">{r.value}</span>
          <span className="min-w-0 truncate text-muted-foreground">{r.label}</span>
          {r.note && <span className="text-muted-foreground">{r.note}</span>}
        </div>
      ))}
      {footer && <p className="text-muted-foreground">{footer}</p>}
    </div>
  );
}

export type ChartView = "chart" | "table";

/** The chart / table switch beside a chart's title. */
export function ViewToggle({ title, view, onView }: { title: string; view: ChartView; onView: (v: ChartView) => void }) {
  return (
    <div role="group" aria-label={CHART.viewOf(title)} className="flex gap-1">
      {(["chart", "table"] as const).map((v) => (
        <Button key={v} type="button" size="xs" variant="ghost" aria-pressed={view === v} className={cn(view === v && "bg-muted")} onClick={() => onView(v)}>
          {CHART.view[v]}
        </Button>
      ))}
    </div>
  );
}

/** A chart's card: its title, a hint, the switch; the chart or its table view; what sits below (a list opened by a
 * click). `aside`: what heads the card beside the hint (a legend). */
export function ChartCard({
  title,
  hint,
  aside,
  chart,
  table,
  below,
  className,
}: {
  title: string;
  hint?: ReactNode;
  aside?: ReactNode;
  chart: ReactNode;
  table: ReactNode;
  below?: ReactNode;
  className?: string;
}) {
  const [view, setView] = useState<ChartView>("chart");
  return (
    <section aria-label={title} className={cn("space-y-3 rounded-xl border bg-background px-4 py-3", className)}>
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 className="text-sm font-medium">{title}</h2>
        {hint && <p className="min-w-0 flex-1 text-xs text-muted-foreground">{hint}</p>}
        <ViewToggle title={title} view={view} onView={setView} />
      </header>
      {aside}
      {view === "chart" ? chart : <ChartTableFrame>{table}</ChartTableFrame>}
      {below}
    </section>
  );
}

/** The table view's frame: it scrolls past 60 % of the window, never the page. */
export function ChartTableFrame({ children }: { children: ReactNode }) {
  return <div className="max-h-[60dvh] overflow-auto">{children}</div>;
}

export const TH = "py-1 pr-3 text-left font-normal text-muted-foreground";
export const TD = "py-1 pr-3 font-mono tabular-nums";

/** A table view: a head row, then rows; a row with `onOpen` is a button for its whole width. */
export function ChartTable({
  head,
  rows,
  label,
}: {
  head: readonly ReactNode[];
  rows: readonly { key: string; cells: readonly ReactNode[]; onOpen?: () => void; label?: string }[];
  label?: string;
}) {
  return (
    <table className="w-full text-xs" aria-label={label}>
      <thead>
        <tr>
          {head.map((h, i) => (
            <th key={i} className={TH}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr
            key={r.key}
            className={cn("border-t align-top", r.onOpen && "cursor-pointer hover:bg-muted/40")}
            onClick={r.onOpen}
            onKeyDown={(e) => {
              if (r.onOpen && (e.key === "Enter" || e.key === " ")) {
                e.preventDefault();
                r.onOpen();
              }
            }}
            tabIndex={r.onOpen ? 0 : undefined}
            aria-label={r.onOpen ? r.label : undefined}
          >
            {r.cells.map((c, i) => (
              <td key={i} className={i === 0 ? "py-1 pr-3" : TD}>
                {c}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** An element's width, measured once mounted and on every resize (0 before: a static render). */
export function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)));
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}
