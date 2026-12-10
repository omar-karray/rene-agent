"use client";

/**
 * « Trend »: each model's pass rate per version of the pass, from the latest complete session of each area. A point
 * is hollow when partial (an area had no complete session of that model at that version), and its tooltip and the
 * table say which areas; the table also names the sessions each point read.
 */
import { CartesianGrid, Line, LineChart, Tooltip, XAxis, YAxis, type TooltipContentProps } from "recharts";
import type { NameType, ValueType } from "recharts/types/component/DefaultTooltipContent";
import { BENCH } from "../dictionary";
import { COLOR, modelColors } from "./colors";
import { percent } from "./format";
import { AXIS_TICK, Section, Swatch, TD, TH, Tip, type View } from "./parts";
import { nameOf, trendRows, type TrendRow } from "./pass";
import type { Results } from "./types";

const W = BENCH.results.trend;

export function TrendSection({ r, view }: { r: Results; view?: View }) {
  return <Section title={W.title} hint={r.trend_note ?? W.hint} view={view} chart={<TrendChart r={r} />} table={<TrendTable r={r} />} />;
}

function TrendChart({ r }: { r: Results }) {
  const rows = trendRows(r);
  const colors = modelColors(r.models);
  if (rows.length === 0) return <p className="text-xs text-muted-foreground">{W.none}</p>;
  return (
    <div role="img" aria-label={W.chartLabel(rows.length)}>
      <LineChart responsive data={rows} style={{ width: "100%", height: 220 }} margin={{ top: 12, right: 24, bottom: 4, left: 0 }}>
        <CartesianGrid vertical={false} strokeDasharray="2 4" className="stroke-border" />
        <XAxis dataKey="label" tick={AXIS_TICK} axisLine={{ className: "stroke-border" }} tickLine={false} padding={{ left: 24, right: 24 }} />
        <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} unit="%" width={44} tick={AXIS_TICK} axisLine={false} tickLine={false} />
        <Tooltip cursor={{ className: "stroke-border" }} content={(props) => <TrendTip {...props} r={r} />} />
        {(r.trend ?? []).map((s) => {
          const color = COLOR[colors.get(s.model) ?? "model-other"];
          return (
            <Line
              key={s.model}
              name={nameOf(r, s.model)}
              dataKey={(row: TrendRow) => row.values[s.model] ?? null}
              stroke={color}
              strokeWidth={2}
              connectNulls={false}
              isAnimationActive={false}
              dot={(props: { cx?: number; cy?: number; index?: number; payload?: TrendRow }) => {
                const point = props.payload?.points[s.model];
                if (props.cx === undefined || props.cy === undefined || !point) return <g key={`${s.model}-${props.index}`} />;
                return (
                  <circle
                    key={`${s.model}-${props.index}`}
                    cx={props.cx}
                    cy={props.cy}
                    r={4.5}
                    fill={point.partial ? "var(--background)" : color}
                    stroke={point.partial ? color : "var(--background)"}
                    strokeWidth={2}
                  />
                );
              }}
              activeDot={{ r: 6, stroke: "var(--background)", strokeWidth: 2 }}
            />
          );
        })}
      </LineChart>
      <p className="text-xs text-muted-foreground">{W.hollow}</p>
    </div>
  );
}

function TrendTip({ active, payload, r }: Pick<TooltipContentProps<ValueType, NameType>, "active" | "payload"> & { r: Results }) {
  const row = active ? (payload?.[0]?.payload as TrendRow | undefined) : undefined;
  if (!row) return null;
  const colors = modelColors(r.models);
  return (
    <Tip>
      <p className="font-medium">{W.of(row.label)}</p>
      {(r.trend ?? []).map((s) => {
        const point = row.points[s.model];
        return (
          <p key={s.model} className="font-mono tabular-nums">
            <Swatch color={colors.get(s.model) ?? "model-other"} className="mr-1.5 align-middle" />
            {nameOf(r, s.model)}: {point ? W.point(percent(point.pass_rate), point.passed, point.judged) : W.noPoint}
            {point?.partial && <span className="block font-sans text-warn">{W.partial(point.missing)}</span>}
          </p>
        );
      })}
    </Tip>
  );
}

function TrendTable({ r }: { r: Results }) {
  const rows = trendRows(r);
  const trend = r.trend ?? [];
  if (rows.length === 0) return <p className="text-xs text-muted-foreground">{W.none}</p>;
  return (
    <table className="w-full text-xs">
      <thead>
        <tr>
          <th className={TH}>{W.version}</th>
          {trend.map((s) => (
            <th key={s.model} className={TH}>
              {nameOf(r, s.model)}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.version} className="border-t align-top">
            <td className={TD}>{row.label}</td>
            {trend.map((s) => {
              const point = row.points[s.model];
              return (
                <td key={s.model} className={TD}>
                  {point ? W.point(percent(point.pass_rate), point.passed, point.judged) : BENCH.common.none}
                  {point && <span className="block font-sans text-muted-foreground">{W.sessions(point.sessions)}</span>}
                  {point?.partial && <span className="block font-sans text-warn">{W.partial(point.missing)}</span>}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
