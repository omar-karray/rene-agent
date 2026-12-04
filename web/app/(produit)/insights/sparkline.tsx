"use client";

import { Bar, BarChart, Rectangle, type BarShapeProps } from "recharts";
import { SIGNAL_FILL } from "../_components/status";

const WIDTH = 96;
const HEIGHT = 28;
const RECENT_WEEKS = 2; // the trend's recent window (14 days): the bars the « En hausse » badge reads

/**
 * A theme's feedback per week, the last 8 weeks, oldest first, as the API counted them (`trend.weeks`). Fixed size,
 * no animation. When the theme spikes, the last two bars (the badge's 14 days) are amber; otherwise all neutral.
 * The numbers themselves are in the label, for screen readers and on hover.
 */
export function Sparkline({ weeks, spike, label }: { weeks: number[]; spike: boolean; label: string }) {
  const data = weeks.map((count, week) => ({ week, count }));
  const recentFrom = weeks.length - RECENT_WEEKS;
  return (
    <div role="img" aria-label={label} title={label} className="shrink-0">
      <BarChart width={WIDTH} height={HEIGHT} data={data} margin={{ top: 2, right: 0, bottom: 0, left: 0 }} barCategoryGap={2}>
        <Bar
          dataKey="count"
          isAnimationActive={false}
          minPointSize={1}
          shape={(props: BarShapeProps) => (
            <Rectangle
              {...props}
              radius={1}
              className={
                spike && props.index >= recentFrom
                  ? SIGNAL_FILL.attention
                  : props.index >= recentFrom
                    ? SIGNAL_FILL.neutral
                    : SIGNAL_FILL.muted
              }
            />
          )}
        />
      </BarChart>
    </div>
  );
}
