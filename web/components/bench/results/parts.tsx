"use client";

/**
 * The small pieces every Results block shares: a model's swatch, a section with its chart or its table, a chart's
 * tooltip box, a tile's figure, the tables' cell classes. One look for every block of the page.
 */
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { COLOR, type ModelColor } from "./colors";

const W = BENCH.results;

export const TH = "py-1 pr-3 text-left font-normal text-muted-foreground";
export const TD = "py-1 pr-3 font-mono tabular-nums";
export const AXIS_TICK = { className: "fill-muted-foreground font-mono text-xs" };
export const CARD = "space-y-2 rounded-xl border bg-background px-4 py-3";

export function Swatch({ color, className }: { color: ModelColor; className?: string }) {
  return <span aria-hidden className={cn("inline-block size-2.5 shrink-0 rounded-sm", className)} style={{ background: COLOR[color] }} />;
}

/** A model or a side as every block names it: its swatch, its name, the full key on hover. */
export function Named({ color, name, title }: { color: ModelColor; name: string; title?: string }) {
  return (
    <span className="inline-flex min-w-0 items-center gap-1.5">
      <Swatch color={color} />
      <span className="truncate" title={title}>
        {name}
      </span>
    </span>
  );
}

export type View = "chart" | "table";

/** A titled block with its chart, or its table (the same numbers, for reading or a screen reader). `view` starts it
 * on one; the PO switches. */
export function Section({
  title,
  hint,
  chart,
  table,
  below,
  view: initial = "chart",
}: {
  title: string;
  hint: string;
  chart: ReactNode;
  table: ReactNode;
  below?: ReactNode;
  view?: View;
}) {
  const [view, setView] = useState<View>(initial);
  return (
    <section aria-label={title} className={CARD}>
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 className="text-sm font-medium">{title}</h2>
        <p className="min-w-0 flex-1 text-xs text-muted-foreground">{hint}</p>
        <ViewSwitch label={W.view.label(title)} view={view} onView={setView} />
      </header>
      {view === "chart" ? chart : <div className="max-h-[60dvh] overflow-auto">{table}</div>}
      {below}
    </section>
  );
}

export function ViewSwitch({ label, view, onView }: { label: string; view: View; onView: (v: View) => void }) {
  return (
    <div role="group" aria-label={label} className="flex gap-1">
      {(["chart", "table"] as const).map((v) => (
        <Button key={v} size="xs" variant="ghost" aria-pressed={view === v} className={cn(view === v && "bg-muted")} onClick={() => onView(v)}>
          {W.view[v]}
        </Button>
      ))}
    </div>
  );
}

/** A chart's tooltip box. */
export function Tip({ children }: { children: ReactNode }) {
  return <div className="max-w-96 space-y-0.5 rounded-md border bg-popover px-3 py-2 text-xs shadow-sm">{children}</div>;
}

/** A tile's figure: its label, the value large, a note below. */
export function Stat({ label, value, note }: { label: string; value: ReactNode; note?: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-mono text-lg leading-tight tabular-nums">{value}</dd>
      {note && <dd className="text-muted-foreground">{note}</dd>}
    </div>
  );
}
