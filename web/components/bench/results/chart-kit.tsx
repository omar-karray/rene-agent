/** What Results' charts and tables share: the models' colours, the axis ticks, the table cells, a swatch, a tooltip. */
import type { ReactNode } from "react";
import type { ModelColor } from "@/lib/bench-results";
import { cn } from "@/lib/utils";

export const COLOR: Record<ModelColor, string> = { "model-1": "var(--model-1)", "model-2": "var(--model-2)", "model-other": "var(--model-other)" };
export const AXIS_TICK = { className: "fill-muted-foreground font-mono text-xs" };
export const TH = "py-1 pr-3 text-left font-normal text-muted-foreground";
export const TD = "py-1 pr-3 font-mono tabular-nums";
export const VERDICT_TONE: Record<string, string> = { pass: "text-ok", partial: "text-warn", fail: "text-bad" };

export function Swatch({ color, className }: { color: ModelColor; className?: string }) {
  return <span aria-hidden className={cn("inline-block size-2.5 shrink-0 rounded-sm", className)} style={{ background: COLOR[color] }} />;
}

export function Tip({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("max-w-80 space-y-0.5 rounded-md border bg-popover px-3 py-2 text-xs shadow-sm", className)}>{children}</div>;
}
