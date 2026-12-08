"use client";

import {
  CartesianGrid,
  LabelList,
  ReferenceLine,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipContentProps,
} from "recharts";
import type { NameType, ValueType } from "recharts/types/component/DefaultTooltipContent";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, type Locale } from "@/lib/i18n/locale";
import type { FeatureItem } from "@/lib/plan";
import { SIGNAL_FILL } from "../_components/status";

const HEIGHT = 320;

type Point = { id: number; rank: number; title: string; value: number; effort: number };

/**
 * Value against effort, one dot per feature of the plan labelled with its plan position, and the two medians the API
 * used for the quadrants (`PlanView.value_effort`) as dashed lines. Drawing only: every coordinate is the API's. The
 * lists under the chart say the same thing for keyboards and screen readers.
 */
export function QuadrantChart({
  items,
  lines,
  locale,
  t,
}: {
  items: FeatureItem[];
  lines: { value_median: number; effort_median: number };
  locale: Locale;
  t: Dictionary;
}) {
  const data: Point[] = items.map((i) => ({
    id: i.request_id,
    rank: i.position,
    title: i.title,
    value: i.value,
    effort: i.effort.points,
  }));
  const n = (value: number) => formatNumber(value, locale, 2);
  return (
    <figure className="flex flex-col gap-2">
      <div role="img" aria-label={t.ranking.quadrantChart(items.length)} className="w-full">
        <ScatterChart
          responsive
          style={{ width: "100%", height: HEIGHT }}
          margin={{ top: 12, right: 16, bottom: 28, left: 8 }}
        >
          <CartesianGrid strokeDasharray="2 4" className="stroke-border" />
          <XAxis
            type="number"
            dataKey="effort"
            name={t.ranking.quadrantAxes.effort}
            tick={{ className: "fill-muted-foreground font-mono text-xs" }}
            axisLine={{ className: "stroke-border" }}
            tickLine={{ className: "stroke-border" }}
            label={{ value: t.ranking.quadrantAxes.effort, position: "insideBottom", offset: -16, className: "fill-muted-foreground text-xs" }}
          />
          <YAxis
            type="number"
            dataKey="value"
            name={t.ranking.quadrantAxes.value}
            tick={{ className: "fill-muted-foreground font-mono text-xs" }}
            axisLine={{ className: "stroke-border" }}
            tickLine={{ className: "stroke-border" }}
            label={{ value: t.ranking.quadrantAxes.value, angle: -90, position: "insideLeft", className: "fill-muted-foreground text-xs" }}
          />
          <ReferenceLine x={lines.effort_median} strokeDasharray="4 4" className="stroke-foreground/35" />
          <ReferenceLine y={lines.value_median} strokeDasharray="4 4" className="stroke-foreground/35" />
          <Tooltip cursor={false} content={(props) => <PointTip {...props} n={n} t={t} />} />
          <Scatter data={data} isAnimationActive={false} className={SIGNAL_FILL.neutral}>
            <LabelList dataKey="rank" position="top" className="fill-foreground font-mono text-xs" />
          </Scatter>
        </ScatterChart>
      </div>
      <figcaption className="text-xs text-muted-foreground">
        {t.ranking.quadrantLines(n(lines.value_median), n(lines.effort_median))}
      </figcaption>
    </figure>
  );
}

function PointTip({
  active,
  payload,
  n,
  t,
}: Pick<TooltipContentProps<ValueType, NameType>, "active" | "payload"> & {
  n: (value: number) => string;
  t: Dictionary;
}) {
  const point = active ? (payload?.[0]?.payload as Point | undefined) : undefined;
  if (!point) return null;
  return (
    <div className="rounded-md border bg-popover px-3 py-2 text-xs shadow-sm">
      <p className="font-medium" lang="fr">
        <span className="font-mono">{point.rank}.</span> {point.title}
      </p>
      <p className="font-mono text-muted-foreground tabular-nums">
        {t.ranking.quadrantAxes.value} {n(point.value)} · {t.ranking.quadrantAxes.effort} {n(point.effort)}
      </p>
    </div>
  );
}
