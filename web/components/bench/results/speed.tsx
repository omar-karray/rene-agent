"use client";

/**
 * « Speed »: seconds per answer, the median and the 95th percentile per model, from every answered turn of the pass
 * together (never an average of per-session figures); timeouts said apart, out of the figures. Its table adds the
 * mean and the tokens.
 */
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis, type TooltipContentProps } from "recharts";
import type { NameType, ValueType } from "recharts/types/component/DefaultTooltipContent";
import { BENCH } from "../dictionary";
import { COLOR, modelColors } from "./colors";
import { secs, tokens } from "./format";
import { AXIS_TICK, Section, Swatch, TD, TH, Tip, type View } from "./parts";
import { speedRows, type SpeedRow } from "./pass";
import type { Results } from "./types";

const W = BENCH.results.speed;

export function SpeedSection({ r, view }: { r: Results; view?: View }) {
  return <Section title={W.title} hint={W.hint} view={view} chart={<SpeedChart r={r} />} table={<SpeedTable r={r} />} />;
}

function SpeedChart({ r }: { r: Results }) {
  const rows = speedRows(r);
  const colors = modelColors(r.models);
  const timeouts = r.models.map((m) => `${m.name} ${r.speed[m.key]?.timeouts ?? 0}`).join(" · ");
  return (
    <figure className="space-y-1">
      <div role="img" aria-label={W.chartLabel}>
        <BarChart
          responsive
          layout="vertical"
          data={rows}
          style={{ width: "100%", height: rows.length * (r.models.length * 16 + 16) + 40 }}
          margin={{ top: 4, right: 40, bottom: 16, left: 8 }}
          barGap={2}
        >
          <CartesianGrid horizontal={false} strokeDasharray="2 4" className="stroke-border" />
          <XAxis type="number" tick={AXIS_TICK} axisLine={false} tickLine={false} unit=" s" />
          <YAxis type="category" dataKey="label" width={110} tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <Tooltip cursor={{ className: "fill-muted/60" }} content={(props) => <SpeedTip {...props} r={r} />} />
          {r.models.map((m) => (
            <Bar
              key={m.key}
              name={m.name}
              dataKey={(row: SpeedRow) => row.values[m.key] ?? 0}
              fill={COLOR[colors.get(m.key) ?? "model-other"]}
              radius={[0, 4, 4, 0]}
              maxBarSize={12}
              isAnimationActive={false}
            />
          ))}
        </BarChart>
      </div>
      <figcaption className="text-xs text-muted-foreground">{W.timeouts(timeouts)}</figcaption>
    </figure>
  );
}

function SpeedTip({ active, payload, r }: Pick<TooltipContentProps<ValueType, NameType>, "active" | "payload"> & { r: Results }) {
  const row = active ? (payload?.[0]?.payload as SpeedRow | undefined) : undefined;
  if (!row) return null;
  const colors = modelColors(r.models);
  return (
    <Tip>
      <p className="font-medium">{row.label}</p>
      {r.models.map((m) => (
        <p key={m.key} className="flex items-center gap-1.5 font-mono tabular-nums">
          <Swatch color={colors.get(m.key) ?? "model-other"} />
          {m.name}: {W.over(secs(row.values[m.key]), r.speed[m.key]?.answers ?? 0)}
        </p>
      ))}
    </Tip>
  );
}

function SpeedTable({ r }: { r: Results }) {
  return (
    <table className="w-full text-xs">
      <thead>
        <tr>
          {W.head.map((h) => (
            <th key={h} className={TH}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {r.models.map((m) => {
          const s = r.speed[m.key];
          if (!s) return null;
          const inPer = tokens(s.input_per_answer);
          const outPer = tokens(s.output_per_answer);
          return (
            <tr key={m.key} className="border-t">
              <td className="py-1 pr-3 font-mono">{m.name}</td>
              <td className={TD}>{s.answers}</td>
              <td className={TD}>{secs(s.p50)}</td>
              <td className={TD}>{secs(s.p95)}</td>
              <td className={TD}>{secs(s.mean)}</td>
              <td className={TD}>{s.timeouts}</td>
              <td className={TD}>{tokens(s.input_tokens) ?? W.notReported}</td>
              <td className={TD}>{tokens(s.output_tokens) ?? W.notReported}</td>
              <td className={TD}>{inPer !== null && outPer !== null ? BENCH.results.tiles.tokensPerAnswer(s.input_per_answer as number, s.output_per_answer as number) : BENCH.common.none}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
