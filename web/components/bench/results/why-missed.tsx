"use client";

/**
 * « Why it missed »: the checks that failed in fail and partial answers, per model, the most failed first. A click on
 * a bar or a count lists that model's answers for that check below; a click on one opens it in the side panel. The
 * checks are the target's own: `labels` says them in words when its renderer knows them.
 */
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis, type TooltipContentProps } from "recharts";
import type { NameType, ValueType } from "recharts/types/component/DefaultTooltipContent";
import { Button } from "@/components/ui/button";
import { BENCH } from "../dictionary";
import { COLOR, modelColors } from "./colors";
import type { OpenAnswer } from "./open";
import { AXIS_TICK, CARD, Section, Swatch, TD, TH, Tip, type View } from "./parts";
import { missRows, nameOf, sessionOf, type MissRow } from "./pass";
import type { Missed, Results } from "./types";

const W = BENCH.results.why;

type Chosen = { check: string; model: string };

export function WhyMissed({
  r,
  labels,
  onAnswer,
  view,
  picked: initial = null,
}: {
  r: Results;
  labels: Readonly<Record<string, string>>;
  onAnswer: (at: OpenAnswer) => void;
  view?: View;
  /** The check and model listed below on first render (a test); the PO's click otherwise. */
  picked?: Chosen | null;
}) {
  const rows = missRows(r, labels);
  const [picked, setPicked] = useState<Chosen | null>(initial);
  if (rows.length === 0) {
    return (
      <section aria-label={W.title} className={`${CARD} text-xs text-muted-foreground`}>
        <h2 className="text-sm font-medium text-foreground">{W.title}</h2>
        {W.clean}
      </section>
    );
  }
  const row = picked && rows.find((x) => x.check === picked.check);
  const below = row && picked && (
    <Listed
      r={r}
      title={W.listed(nameOf(r, picked.model), row.label, (row.questions[picked.model] ?? []).length)}
      answers={row.questions[picked.model] ?? []}
      onClose={() => setPicked(null)}
      onAnswer={onAnswer}
    />
  );
  const pick = (check: string, model: string) => setPicked({ check, model });
  return (
    <Section
      title={W.title}
      hint={W.hint}
      view={view}
      chart={<MissChart r={r} rows={rows} onPick={pick} />}
      table={<MissTable r={r} rows={rows} onPick={pick} />}
      below={below}
    />
  );
}

function Listed({
  r,
  title,
  answers,
  onClose,
  onAnswer,
}: {
  r: Results;
  title: string;
  answers: Missed[];
  onClose: () => void;
  onAnswer: (at: OpenAnswer) => void;
}) {
  return (
    <div className="space-y-1 border-t pt-2 text-xs">
      <p className="flex items-center gap-2">
        <span className="font-medium">{title}</span>
        <Button size="xs" variant="ghost" onClick={onClose}>
          {W.close}
        </Button>
      </p>
      <ul className="flex flex-wrap gap-1.5">
        {answers.map((m) => {
          const session = sessionOf(r, m.session_id)?.name ?? `#${m.session_id}`;
          return (
            <li key={m.answer_id}>
              <Button
                size="xs"
                variant="outline"
                onClick={() =>
                  onAnswer({ kind: "answer", answerId: m.answer_id, sessionId: m.session_id, questionId: m.question_id, session, area: m.area })
                }
              >
                <span className="font-mono">{m.question_id}</span>
                <span className={m.verdict === "fail" ? "text-bad" : "text-warn"}>{BENCH.common.verdict[m.verdict]}</span>
                <span className="text-muted-foreground">{session}</span>
                <span lang="fr" className="text-muted-foreground">
                  {m.area}
                </span>
              </Button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function MissChart({ r, rows, onPick }: { r: Results; rows: MissRow[]; onPick: (check: string, model: string) => void }) {
  const colors = modelColors(r.models);
  const per = Math.max(r.models.length, 1) * 14 + 12;
  return (
    <div role="img" aria-label={W.chartLabel(rows.length)}>
      <BarChart
        responsive
        layout="vertical"
        data={rows}
        style={{ width: "100%", height: rows.length * per + 32 }}
        margin={{ top: 4, right: 40, bottom: 4, left: 8 }}
        barGap={2}
        barCategoryGap={8}
      >
        <CartesianGrid horizontal={false} strokeDasharray="2 4" className="stroke-border" />
        <XAxis type="number" allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} />
        <YAxis type="category" dataKey="label" width={140} tick={AXIS_TICK} axisLine={false} tickLine={false} interval={0} />
        <Tooltip cursor={{ className: "fill-muted/60" }} content={(props) => <MissTip {...props} r={r} />} />
        {r.models.map((m) => (
          <Bar
            key={m.key}
            name={m.name}
            dataKey={(row: MissRow) => row.counts[m.key] ?? 0}
            fill={COLOR[colors.get(m.key) ?? "model-other"]}
            radius={[0, 4, 4, 0]}
            maxBarSize={12}
            isAnimationActive={false}
            className="cursor-pointer"
            onClick={(entry) => onPick((entry as unknown as { payload: MissRow }).payload.check, m.key)}
          />
        ))}
      </BarChart>
    </div>
  );
}

function MissTip({ active, payload, r }: Pick<TooltipContentProps<ValueType, NameType>, "active" | "payload"> & { r: Results }) {
  const row = active ? (payload?.[0]?.payload as MissRow | undefined) : undefined;
  if (!row) return null;
  const colors = modelColors(r.models);
  return (
    <Tip>
      <p className="font-medium">
        {row.label} {row.label !== row.check && <span className="font-mono text-muted-foreground">{row.check}</span>}
      </p>
      {r.models.map((m) => (
        <p key={m.key} className="flex items-center gap-1.5 font-mono tabular-nums">
          <Swatch color={colors.get(m.key) ?? "model-other"} />
          {m.name}: {row.counts[m.key] ?? 0}
        </p>
      ))}
      <p className="text-muted-foreground">{W.clickHint}</p>
    </Tip>
  );
}


function MissTable({ r, rows, onPick }: { r: Results; rows: MissRow[]; onPick: (check: string, model: string) => void }) {
  return (
    <table className="w-full text-xs">
      <thead>
        <tr>
          <th className={TH}>{W.check}</th>
          {r.models.map((m) => (
            <th key={m.key} className={TH}>
              {m.name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.check} className="border-t">
            <td className="py-1 pr-3">
              {row.label} {row.label !== row.check && <span className="font-mono text-muted-foreground">{row.check}</span>}
            </td>
            {r.models.map((m) => (
              <td key={m.key} className={TD}>
                {row.counts[m.key] ? (
                  <Button size="xs" variant="link" className="h-auto p-0 font-mono" onClick={() => onPick(row.check, m.key)}>
                    {row.counts[m.key]}
                  </Button>
                ) : (
                  0
                )}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
