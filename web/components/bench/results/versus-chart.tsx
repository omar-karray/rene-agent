"use client";

/**
 * The comparison's chart, or its table: per area (per layer within one set), each side's pass rate as a thin bar in
 * its token, the rate at the bar's end; hover lists each side's tally, the difference and the questions whose
 * verdicts differ. A click on a bar or a row opens the group in the side panel.
 */
import { Fragment } from "react";
import { Bar, BarChart, CartesianGrid, LabelList, Tooltip, XAxis, YAxis, type TooltipContentProps } from "recharts";
import type { NameType, ValueType } from "recharts/types/component/DefaultTooltipContent";
import { Button } from "@/components/ui/button";
import { BENCH } from "../dictionary";
import { COLOR, type ModelColor } from "./colors";
import { AXIS_TICK, TD, TH, Tip } from "./parts";
import { SideName, Verdicts } from "./versus-marks";
import { changedIn, chartRows, groupDiff, rate, sideOf, tallyLine, type ChartRow } from "./versus";
import { SIDE_KEYS, type SideKey, type Versus } from "./types";

const W = BENCH.results.versus;
const ROW_PX = 34;
const SHOWN = 8;

type Props = { v: Versus; colors: Record<SideKey, ModelColor>; onGroup: (group: string) => void };

export function VersusChart({ v, colors, onGroup }: Props) {
  const rows = chartRows(v);
  const pick = (entry: unknown) => onGroup((entry as { payload: ChartRow }).payload.name);
  return (
    <div role="img" aria-label={W.chartLabel(v.group_by, rows.length)}>
      <BarChart
        responsive
        layout="vertical"
        data={rows}
        style={{ width: "100%", height: rows.length * ROW_PX + 36 }}
        margin={{ top: 4, right: 48, bottom: 4, left: 8 }}
        barGap={2}
        barCategoryGap={8}
      >
        <CartesianGrid horizontal={false} strokeDasharray="2 4" className="stroke-border" />
        <XAxis type="number" domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} unit="%" tick={AXIS_TICK} axisLine={false} tickLine={false} />
        <YAxis
          type="category"
          dataKey="name"
          width={170}
          axisLine={false}
          tickLine={false}
          interval={0}
          tick={(props: { x: number | string; y: number | string; payload: { value: unknown } }) => {
            const name = String(props.payload.value);
            return (
              <text x={Number(props.x) - 6} y={Number(props.y)} dy={4} textAnchor="end" className="fill-foreground text-xs" lang="fr">
                {name.length > 26 ? `${name.slice(0, 25)}…` : name}
              </text>
            );
          }}
        />
        <Tooltip cursor={{ className: "fill-muted/60" }} content={(props) => <VersusTip {...props} v={v} colors={colors} />} />
        {SIDE_KEYS.map((k) => (
          <Bar
            key={k}
            dataKey={k}
            name={sideOf(v, k).label}
            fill={COLOR[colors[k]]}
            radius={[0, 4, 4, 0]}
            maxBarSize={10}
            isAnimationActive={false}
            className="cursor-pointer"
            onClick={pick}
          >
            <LabelList
              dataKey={k}
              content={(props) =>
                props.value === null || props.value === undefined ? null : (
                  <text
                    x={Number(props.x) + Number(props.width) + 6}
                    y={Number(props.y) + Number(props.height) / 2}
                    dy={4}
                    className="fill-muted-foreground font-mono text-[11px]"
                  >
                    {Math.round(Number(props.value))}%
                  </text>
                )
              }
            />
          </Bar>
        ))}
      </BarChart>
    </div>
  );
}

function VersusTip({
  active,
  payload,
  v,
  colors,
}: Pick<TooltipContentProps<ValueType, NameType>, "active" | "payload"> & { v: Versus; colors: Record<SideKey, ModelColor> }) {
  const row = active ? (payload?.[0]?.payload as ChartRow | undefined) : undefined;
  if (!row) return null;
  const changed = changedIn(row.group);
  return (
    <Tip>
      <p className="font-medium" lang="fr">
        {row.name}
      </p>
      {SIDE_KEYS.map((k) => (
        <p key={k} className="flex items-center gap-1.5 tabular-nums">
          <SideName v={v} side={k} colors={colors} />
          <span>
            {tallyLine(row.group[k])} · {rate(row.group[k])}
          </span>
        </p>
      ))}
      <p className="font-medium">{W.against(groupDiff(row.group))}</p>
      {changed.length > 0 ? (
        <p className="font-mono">
          <span className="font-sans text-muted-foreground">{W.verdictsDiffer}</span>
          {changed.slice(0, SHOWN).map((q, i) => (
            <Fragment key={q.key}>
              {i > 0 && " · "}
              {q.label} <Verdicts q={q} colors={colors} />
            </Fragment>
          ))}
          {changed.length > SHOWN && W.more(changed.length - SHOWN)}
        </p>
      ) : (
        <p className="text-muted-foreground">{W.noChange}</p>
      )}
      <p className="text-muted-foreground">{W.clickHint}</p>
    </Tip>
  );
}

export function VersusTable({ v, onGroup }: Omit<Props, "colors">) {
  return (
    <div className="max-h-[60dvh] overflow-auto">
      <table className="w-full text-xs">
        <thead>
          <tr>
            {W.head(v.group_by).map((h) => (
              <th key={h} className={TH}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {v.groups.map((g) => (
            <tr key={g.name} className="border-t">
              <td className="py-1 pr-3" lang="fr">
                <Button size="xs" variant="link" className="h-auto p-0" onClick={() => onGroup(g.name)}>
                  {g.name}
                </Button>
              </td>
              <td className={TD}>{tallyLine(g.a)}</td>
              <td className={TD}>{rate(g.a)}</td>
              <td className={TD}>{tallyLine(g.b)}</td>
              <td className={TD}>{rate(g.b)}</td>
              <td className={TD}>{groupDiff(g)}</td>
              <td className={TD}>{g.changed.length}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
