"use client";

import { useState } from "react";
import { CartesianGrid, LabelList, Line, LineChart, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard, ChartLegend, ChartTable, ChartTooltip, TD, TH } from "@/components/kit/console/chart/chart-parts";
import { ColumnChart, type Category, type Series } from "@/components/kit/console/chart/column-chart";
import { Button } from "@/components/ui/button";
import { missRows, percent, secs, speedRows, trendRows, type ModelColor, type Results, type TrendRow } from "@/lib/bench-results";
import { BENCH } from "../dictionary";
import { useTarget } from "../target";
import { COLOR } from "./chart-kit";

/*
 * Results' charts over the pass, model against model (bench round 10, dataviz method; FigCraft « Bench · Results »):
 *
 * - **Why it missed**: grouped columns per failed check, one per model, the count of fail and partial answers that
 *   failed it; the legend says each model's base (« 115 judged »), so counts read against what they count. A click on
 *   a column lists its questions; each opens its session.
 * - **Speed**: grouped columns, the median and the 95th percentile, one per model, the seconds on each cap.
 * - **Trend**: a line per model over the golden versions (change over time), a hollow point where the version is
 *   partial, each line's last value at its end.
 *
 * Every chart in its card with its table view (kit `ChartCard`); colour follows the model (`modelColors`), text wears
 * the text inks; one tooltip per category with every model.
 */

const W = BENCH.results;
type Colors = Map<string, ModelColor>;

const seriesOf = (r: Results, colors: Colors): Series[] =>
  r.models.map((m) => ({ key: m.key, label: m.name, color: COLOR[colors.get(m.key) ?? "model-other"] }));

function Legend({ r, colors, note }: { r: Results; colors: Colors; note?: (key: string) => string }) {
  return <ChartLegend label={W.models} items={seriesOf(r, colors).map((s) => ({ key: s.key, label: s.label, color: s.color, note: note?.(s.key) }))} />;
}

// ── Why it missed ───────────────────────────────────────────────────────────────────────────────────────────────

export function WhyMissed({ r, colors, onOpen }: { r: Results; colors: Colors; onOpen: (session: number, question: string | null) => void }) {
  const rows = missRows(r, useTarget().checkLabels);
  const [chosen, setChosen] = useState<{ check: string; model: string } | null>(null);
  if (rows.length === 0) {
    return (
      <section aria-label={W.why.title} className="rounded-xl border bg-background px-4 py-3 text-xs text-muted-foreground">
        <h2 className="text-sm font-medium text-foreground">{W.why.title}</h2>
        {W.why.none}
      </section>
    );
  }
  const series = seriesOf(r, colors);
  const nameOf = (key: string) => r.models.find((m) => m.key === key)?.name ?? key;
  const categories: Category[] = rows.map((row) => ({ key: row.check, label: row.label, values: Object.fromEntries(r.models.map((m) => [m.key, row.counts[m.key] ?? 0])) }));
  const row = chosen && rows.find((x) => x.check === chosen.check);
  const listed = row && chosen ? (row.questions[chosen.model] ?? []) : [];
  const pick = (check: string, model: string) => setChosen({ check, model });
  return (
    <ChartCard
      title={W.why.title}
      hint={W.why.hint}
      aside={<Legend r={r} colors={colors} note={(k) => W.judged(r.summary[k]?.judged ?? 0)} />}
      chart={
        <ColumnChart
          label={W.why.chart(rows.length)}
          categories={categories}
          series={series}
          format={(v) => String(v)}
          onPick={(c, s) => pick(c.key, s)}
          tooltip={(c) => (
            <ChartTooltip
              title={c.label}
              rows={series.map((s) => ({ key: s.key, color: s.color, value: W.why.count(c.values[s.key] ?? 0), label: `${s.label} · ${W.judged(r.summary[s.key]?.judged ?? 0)}` }))}
              footer={W.why.click}
            />
          )}
        />
      }
      table={
        <ChartTable
          head={[W.why.check, ...r.models.map((m) => m.name)]}
          rows={rows.map((x) => ({
            key: x.check,
            cells: [
              <>
                {x.label} <span className="font-mono text-muted-foreground">{x.check}</span>
              </>,
              ...r.models.map((m) =>
                x.counts[m.key] ? (
                  <Button key={m.key} size="xs" variant="link" className="h-auto p-0 font-mono" onClick={() => pick(x.check, m.key)}>
                    {x.counts[m.key]}
                  </Button>
                ) : (
                  0
                ),
              ),
            ],
          }))}
        />
      }
      below={
        row && chosen ? (
          <div className="space-y-1 border-t pt-2 text-xs">
            <p className="flex items-center gap-2">
              <span className="font-medium">{W.why.listed(nameOf(chosen.model), row.label, listed.length)}</span>
              <Button size="xs" variant="ghost" onClick={() => setChosen(null)}>
                {W.why.close}
              </Button>
            </p>
            <ul className="flex flex-wrap gap-1.5">
              {listed.map((m) => (
                <li key={m.answer_id}>
                  <Button size="xs" variant="outline" className="font-mono" onClick={() => onOpen(m.session_id, m.question_id)}>
                    #{m.session_id} {m.question_id} <span className={m.verdict === "fail" ? "text-bad" : "text-warn"}>{m.verdict}</span>
                    <span lang="fr" className="font-sans text-muted-foreground">
                      {m.area}
                    </span>
                  </Button>
                </li>
              ))}
            </ul>
          </div>
        ) : null
      }
    />
  );
}

// ── Speed ───────────────────────────────────────────────────────────────────────────────────────────────────────

export function SpeedSection({ r, colors }: { r: Results; colors: Colors }) {
  const series = seriesOf(r, colors);
  const categories: Category[] = speedRows(r).map((row) => ({ key: row.stat, label: W.speed.stats[row.stat], values: row.values }));
  const timeouts = r.models.map((m) => `${m.name} ${r.speed[m.key]?.timeouts ?? 0}`).join(" · ");
  return (
    <ChartCard
      title={W.speed.title}
      hint={W.speed.hint}
      aside={<Legend r={r} colors={colors} note={(k) => W.speed.answers(r.speed[k]?.answers ?? 0)} />}
      chart={
        <figure className="space-y-1">
          <ColumnChart
            label={W.speed.chart}
            categories={categories}
            series={series}
            form="columns"
            plot={140}
            format={(v) => v.toFixed(1)}
            tick={(v) => `${v} s`}
            tooltip={(c) => (
              <ChartTooltip
                title={c.label}
                rows={series.map((s) => ({ key: s.key, color: s.color, value: secs(c.values[s.key]), label: `${s.label} · ${W.speed.answers(r.speed[s.key]?.answers ?? 0)}` }))}
              />
            )}
          />
          <figcaption className="text-xs text-muted-foreground">{W.speed.timeouts(timeouts)}</figcaption>
        </figure>
      }
      table={<SpeedTable r={r} />}
    />
  );
}

export function SpeedTable({ r }: { r: Results }) {
  const tokens = (n: number | null) => (n === null ? W.speed.notReported : n.toLocaleString("en"));
  const whole = (n: number) => Math.round(n).toLocaleString("en");
  return (
    <ChartTable
      head={W.speed.head}
      rows={r.models.flatMap((m) => {
        const s = r.speed[m.key];
        if (!s) return [];
        return [
          {
            key: m.key,
            cells: [
              <span key="n" className="font-mono">
                {m.name}
              </span>,
              s.answers,
              secs(s.p50),
              secs(s.p95),
              secs(s.mean),
              s.timeouts,
              tokens(s.input_tokens),
              tokens(s.output_tokens),
              s.input_per_answer === null || s.output_per_answer === null ? "—" : W.speed.perAnswer(whole(s.input_per_answer), whole(s.output_per_answer)),
            ],
          },
        ];
      })}
    />
  );
}

// ── Trend ───────────────────────────────────────────────────────────────────────────────────────────────────────

export function TrendSection({ r, colors }: { r: Results; colors: Colors }) {
  const trend = r.trend ?? [];
  const nameOf = (key: string) => r.models.find((m) => m.key === key)?.name ?? key;
  return (
    <ChartCard
      title={W.trend.title}
      hint={r.trend_note ?? W.trend.hint}
      aside={
        trend.length > 0 && (
          <ChartLegend label={W.trend.legend} items={trend.map((s) => ({ key: s.model, label: nameOf(s.model), color: COLOR[colors.get(s.model) ?? "model-other"], shape: "line" }))} />
        )
      }
      chart={<TrendChart r={r} colors={colors} />}
      table={<TrendTable r={r} />}
    />
  );
}

function TrendChart({ r, colors }: { r: Results; colors: Colors }) {
  const rows = trendRows(r);
  if (rows.length === 0) return <p className="text-xs text-muted-foreground">{W.trend.none}</p>;
  const last = (model: string) => rows.reduce((at, row, i) => (row.values[model] != null ? i : at), -1);
  return (
    <div role="figure" aria-label={W.trend.chart(rows.length)}>
      <LineChart responsive data={rows} style={{ width: "100%", height: 220 }} margin={{ top: 12, right: 48, bottom: 4, left: 0 }}>
        <CartesianGrid vertical={false} className="stroke-border" />
        <XAxis dataKey="label" tick={{ className: "fill-muted-foreground font-mono text-[11px]" }} axisLine={{ className: "stroke-input" }} tickLine={false} padding={{ left: 24, right: 24 }} />
        <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} unit="%" width={44} tick={{ className: "fill-muted-foreground font-mono text-[11px]" }} axisLine={false} tickLine={false} />
        <Tooltip cursor={{ className: "stroke-input" }} content={({ active, payload }) => (active ? <TrendTip r={r} colors={colors} row={payload?.[0]?.payload as TrendRow | undefined} /> : null)} />
        {(r.trend ?? []).map((s) => {
          const color = COLOR[colors.get(s.model) ?? "model-other"];
          const end = last(s.model);
          return (
            <Line
              key={s.model}
              name={r.models.find((m) => m.key === s.model)?.name ?? s.model}
              dataKey={(row: TrendRow) => row.values[s.model] ?? null}
              stroke={color}
              strokeWidth={2}
              connectNulls={false}
              isAnimationActive={false}
              dot={(props: { cx?: number; cy?: number; index?: number; payload?: TrendRow }) => {
                const point = props.payload?.points[s.model];
                if (props.cx === undefined || props.cy === undefined || !point) return <g key={`${s.model}-${props.index}`} />;
                // a partial point (an area with no complete session) is drawn hollow; a 2 px surface ring keeps it apart
                return (
                  <circle
                    key={`${s.model}-${props.index}`}
                    cx={props.cx}
                    cy={props.cy}
                    r={4}
                    fill={point.partial ? "var(--background)" : color}
                    stroke={point.partial ? color : "var(--background)"}
                    strokeWidth={2}
                  />
                );
              }}
              activeDot={{ r: 5, stroke: "var(--background)", strokeWidth: 2 }}
            >
              <LabelList
                dataKey={(row: TrendRow) => row.values[s.model] ?? null}
                content={(props) =>
                  props.index === end && props.value != null ? (
                    <text x={Number(props.x) + 8} y={Number(props.y)} dy={4} className="fill-muted-foreground font-mono text-[11px]">
                      {Math.round(Number(props.value))}%
                    </text>
                  ) : null
                }
              />
            </Line>
          );
        })}
      </LineChart>
      <p className="text-xs text-muted-foreground">{W.trend.hollow}</p>
    </div>
  );
}

function TrendTip({ r, colors, row }: { r: Results; colors: Colors; row: TrendRow | undefined }) {
  if (!row) return null;
  return (
    <ChartTooltip
      title={W.trend.golden(row.label)}
      rows={(r.trend ?? []).map((s) => {
        const point = row.points[s.model];
        return {
          key: s.model,
          color: COLOR[colors.get(s.model) ?? "model-other"],
          value: point ? `${percent(point.pass_rate)} (${point.passed}/${point.judged})` : W.trend.noComplete,
          label: r.models.find((m) => m.key === s.model)?.name ?? s.model,
          note: point?.partial ? <span className="text-warn">{W.trend.partial(point.missing)}</span> : undefined,
        };
      })}
    />
  );
}

function TrendTable({ r }: { r: Results }) {
  const rows = trendRows(r);
  const trend = r.trend ?? [];
  return (
    <table className="w-full text-xs">
      <thead>
        <tr>
          <th className={TH}>{W.trend.version}</th>
          {trend.map((s) => (
            <th key={s.model} className={TH}>
              {r.models.find((m) => m.key === s.model)?.name ?? s.model}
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
                  {point ? `${percent(point.pass_rate)} (${point.passed}/${point.judged})` : "—"}
                  {point && <span className="block font-sans text-muted-foreground">{W.trend.sessions(point.sessions)}</span>}
                  {point?.partial && <span className="block font-sans text-warn">{W.trend.partial(point.missing)}</span>}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
