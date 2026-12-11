"use client";

import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, Tooltip, XAxis, YAxis, type TooltipContentProps } from "recharts";
import type { NameType, ValueType } from "recharts/types/component/DefaultTooltipContent";
import { QueryError } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  anyRunning,
  incompleteLines,
  missRows,
  modelColors,
  notAnsweredTotal,
  parseSessionIds,
  percent,
  secs,
  sourceLine,
  speedRows,
  tiles,
  trendRows,
  unansweredLine,
  type GradeStep,
  type MissRow,
  type ModelColor,
  type ModelRef,
  type OpenAt,
  type Results,
  type TrendRow,
} from "@/lib/bench-results";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { GradeLine } from "../grading/grade-icon";
import { useTarget } from "../target";
import { AXIS_TICK, COLOR, Swatch, TD, TH, Tip } from "./chart-kit";
import { resultsApi, useGradeScale } from "./client";
import { SessionsPicker } from "./session-picker";
import type { ResultsParts } from "./target-parts";
import { VersusSection } from "./bench-versus";
import { ActionHint } from "../action-hint";

/*
 * « Results » (ADR-096, ADR-120): one bench pass across sets, model against model. By default the latest golden pass
 * (the latest session of each model on each golden area's latest version); any sessions by id otherwise. Every number
 * is the API's (`GET /console/bench/results`, counted by code from the stored answers); the rows each chart draws are
 * shaped in lib/bench-results.ts. A session is one model: its name and description say what it ran. A turn that never
 * got its chance is « not answered », out of every rate, said in a banner with its cause. Each chart has a table view;
 * a click opens the session. Colour: one per model (blue, magenta, grey for any further one), in every chart and every
 * popover beside the model's name; verdicts in the signal colours with their labels. The PO's grade (1 to 5, a face
 * and a number, the API's scale) sits beside code's verdict, never merged. « Comparison » (`bench-versus.tsx`): two
 * sides per area, what changed, the target's figures, and a side panel with each answer and its trace.
 *
 * What is the system under test's own (René: his gates, code's gates, tools) is drawn by its renderer: one figure
 * block per model through `useTarget().Summary`, or, when the page passes them (`parts`), its tables with a column per
 * model. English only (ADR-025).
 */

const W = BENCH.results;
const POLL_MS = 5000;

/** `parts`: the target's own tables (René's: `RENE_RESULTS`); `sessions` and `sides`: where the tab opens (a link's
 * `?sessions=7,9`, `?a=7&b=9`), the latest golden pass and model against model otherwise. */
export function BenchResults({
  onOpen,
  parts = {},
  sessions = null,
  sides = null,
}: {
  onOpen: (at: OpenAt) => void;
  parts?: ResultsParts;
  sessions?: number[] | null;
  sides?: { a: number; b: number } | null;
}) {
  const [given, setGiven] = useState<number[] | null>(sessions?.length ? sessions : null);
  const scale = useGradeScale();
  const results = useQuery({
    queryKey: ["bench", "results", given],
    queryFn: () => resultsApi.results(given),
    refetchInterval: (q) => (q.state.data && anyRunning(q.state.data) ? POLL_MS : false),
    placeholderData: (previous) => previous,
  });
  const r = results.data;
  return (
    <div className="space-y-4">
      <SelectionBar results={r} given={given} onGiven={setGiven} />
      {results.error && <QueryError error={results.error} />}
      {!r && results.isPending && <Skeleton className="h-64" />}
      {r && <Body r={r} given={given} sides={sides} scale={scale} parts={parts} onOpen={onOpen} />}
    </div>
  );
}

export function Body({
  r,
  given,
  sides = null,
  scale,
  parts,
  onOpen,
}: {
  r: Results;
  given: number[] | null;
  sides?: { a: number; b: number } | null;
  scale: readonly GradeStep[];
  parts: ResultsParts;
  onOpen: (at: OpenAt) => void;
}) {
  const setOf = new Map(r.selection.sessions.map((s) => [s.session_id, s.set_id]));
  const open = (session: number, question: string | null = null) => {
    const setId = setOf.get(session);
    if (setId) onOpen({ setId, session, question });
  };
  if (r.models.length === 0) {
    return <p className="rounded-md border px-3 py-6 text-center text-sm text-muted-foreground">{r.selection.sessions.length === 0 ? W.noSession : W.noAnswer}</p>;
  }
  const colors = modelColors(r.models);
  const { CodeGates } = parts;
  return (
    <>
      <Banners r={r} />
      <Tiles r={r} scale={scale} />
      <ModelLegend models={r.models} colors={colors} />
      <VersusSection given={given} sides={sides} scale={scale} parts={parts} onOpen={onOpen} />
      <WhyMissed r={r} colors={colors} onOpen={open} />
      {CodeGates && <CodeGates results={r} onOpen={open} />}
      <Section title={W.speed.title} hint={W.speed.hint} chart={<SpeedChart r={r} colors={colors} />} table={<SpeedTable r={r} />} />
      <Section
        title={W.trend.title}
        hint={r.trend_note ?? W.trend.hint}
        chart={<TrendChart r={r} colors={colors} />}
        table={<TrendTable r={r} />}
      />
      <LayersAndGates r={r} parts={parts} />
    </>
  );
}

// ── The selection ───────────────────────────────────────────────────────────────────────────────────────────────

function SelectionBar({
  results,
  given,
  onGiven,
}: {
  results: Results | undefined;
  given: number[] | null;
  onGiven: (ids: number[] | null) => void;
}) {
  const [draft, setDraft] = useState("");
  const parsed = parseSessionIds(draft);
  const refused = draft.trim() !== "" && parsed === null;
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm" variant="outline" aria-pressed={given === null} className={cn(given === null && "bg-muted")} onClick={() => onGiven(null)}>
          {W.selection.defaultPass}
        </Button>
        <SessionsPicker
          shown={results?.selection.sessions ?? []}
          onRead={(ids) => {
            setDraft(ids.join(", "));
            onGiven(ids);
          }}
        />
        <form
          className="flex items-center gap-1.5"
          onSubmit={(e) => {
            e.preventDefault();
            if (parsed?.length) onGiven(parsed);
          }}
        >
          <label htmlFor="results-sessions" className="text-xs text-muted-foreground">
            {W.selection.typeIds}
          </label>
          <Input
            id="results-sessions"
            className="h-7 w-56 font-mono text-xs"
            placeholder={W.selection.idsPlaceholder}
            value={draft}
            aria-invalid={refused}
            onChange={(e) => setDraft(e.target.value)}
          />
          <Button size="sm" variant="outline" type="submit" disabled={!parsed?.length}>
            {W.selection.read}
          </Button>
          {results && results.selection.sessions.length > 0 && (
            <Button size="sm" variant="ghost" type="button" onClick={() => setDraft(results.selection.sessions.map((s) => s.session_id).join(", "))}>
              {W.selection.edit}
            </Button>
          )}
        </form>
        {refused && <span className="text-xs text-bad">{W.selection.refused}</span>}
      </div>
      {results && <p className="text-xs text-muted-foreground">{sourceLine(results)}</p>}
    </div>
  );
}

export function Banners({ r }: { r: Results }) {
  const unanswered = unansweredLine(r);
  const missing = incompleteLines(r);
  if (r.complete || (!unanswered && missing.length === 0)) return null;
  return (
    <div role="status" className="space-y-0.5 rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
      <p className="font-medium">{W.incomplete}</p>
      {unanswered && <p>{unanswered}.</p>}
      {missing.map((line) => (
        <p key={line}>{line}.</p>
      ))}
    </div>
  );
}

// ── The headline ────────────────────────────────────────────────────────────────────────────────────────────────

export function Tiles({ r, scale }: { r: Results; scale: readonly GradeStep[] }) {
  return (
    <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3" aria-label={W.tiles.label}>
      {tiles(r, scale).map((t) => (
        <li key={t.key} className="space-y-2 rounded-xl border bg-background px-4 py-3">
          <p className="flex items-center gap-2 text-sm font-medium">
            <Swatch color={t.color} />
            <span className="truncate" title={t.key}>
              {t.name}
            </span>
            <span className="font-mono text-[10px] text-muted-foreground">{t.provider}</span>
          </p>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
            <Stat label={W.tiles.passRate} value={t.passRate} note={t.passLine} />
            <Stat label={W.tiles.answered} value={t.answered} note={t.notAnswered ? W.tiles.notAnswered(t.notAnswered) : W.tiles.everyTurn} />
            <Stat label={W.tiles.median} value={t.median} note={W.tiles.perAnswer} />
            <Stat label={W.tiles.tokens} value={t.tokens.split(" per ")[0]} note={t.tokens.includes(" per ") ? W.tiles.tokensPer : ""} />
            <Stat
              label={W.tiles.grade}
              value={t.grade}
              note={<GradeLine parts={t.grades} none={BENCH.common.notGraded} />}
              title={W.tiles.gradeHint}
              className="col-span-2"
            />
          </dl>
        </li>
      ))}
    </ul>
  );
}

function Stat({ label, value, note, title, className }: { label: string; value: string; note: ReactNode; title?: string; className?: string }) {
  return (
    <ActionHint hint={title}>
      <div className={className}>
        <dt className="text-muted-foreground">{label}</dt>
        {/* A figure reads large; words (« not reported ») stay at the note's size, so a tile keeps its rows aligned. */}
        <dd className={/\d|^—$/.test(value) ? "font-mono text-lg leading-tight tabular-nums" : "py-1 leading-tight text-muted-foreground"}>{value}</dd>
        {note && <dd className="text-muted-foreground">{note}</dd>}
      </div>
    </ActionHint>
  );
}

function ModelLegend({ models, colors }: { models: ModelRef[]; colors: Map<string, ModelColor> }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground" aria-label={W.models}>
      {models.map((m) => (
        <li key={m.key} className="flex items-center gap-1.5">
          <Swatch color={colors.get(m.key) ?? "model-other"} />
          {m.name}
          {m.variants.length > 0 && <span className="font-mono text-[10px]">{W.variants(m.variants)}</span>}
        </li>
      ))}
    </ul>
  );
}

// ── A section: its chart, or its table ─────────────────────────────────────────────────────────────────────────

function Section({ title, hint, chart, table, below }: { title: string; hint: string; chart: ReactNode; table: ReactNode; below?: ReactNode }) {
  const [view, setView] = useState<"chart" | "table">("chart");
  return (
    <section aria-label={title} className="space-y-2 rounded-xl border bg-background px-4 py-3">
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 className="text-sm font-medium">{title}</h2>
        <p className="min-w-0 flex-1 text-xs text-muted-foreground">{hint}</p>
        <div role="group" aria-label={W.viewOf(title)} className="flex gap-1">
          {(["chart", "table"] as const).map((v) => (
            <Button key={v} size="xs" variant="ghost" aria-pressed={view === v} className={cn(view === v && "bg-muted")} onClick={() => setView(v)}>
              {W.view[v]}
            </Button>
          ))}
        </div>
      </header>
      {view === "chart" ? chart : <div className="max-h-[60dvh] overflow-auto">{table}</div>}
      {below}
    </section>
  );
}

type TipOf = { r: Results; colors: Map<string, ModelColor> };

// ── Why it missed ───────────────────────────────────────────────────────────────────────────────────────────────

export function WhyMissed({
  r,
  colors,
  onOpen,
}: {
  r: Results;
  colors: Map<string, ModelColor>;
  onOpen: (session: number, question: string | null) => void;
}) {
  const rows = missRows(r, useTarget().checkLabels);
  const [chosen, setChosen] = useState<{ check: string; model: string } | null>(null);
  const row = chosen && rows.find((x) => x.check === chosen.check);
  const listed = row && chosen ? (row.questions[chosen.model] ?? []) : [];
  const nameOf = (key: string) => r.models.find((m) => m.key === key)?.name ?? key;
  const below =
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
                #{m.session_id} {m.question_id} <span className={m.verdict === "fail" ? "text-bad" : "text-warn"}>{m.verdict === "fail" ? "✗" : "~"}</span>
                <span lang="fr" className="font-sans text-muted-foreground">
                  {m.area}
                </span>
              </Button>
            </li>
          ))}
        </ul>
      </div>
    ) : null;
  if (rows.length === 0) {
    return (
      <section aria-label={W.why.title} className="rounded-xl border bg-background px-4 py-3 text-xs text-muted-foreground">
        <h2 className="text-sm font-medium text-foreground">{W.why.title}</h2>
        {W.why.none}
      </section>
    );
  }
  const pick = (check: string, model: string) => setChosen({ check, model });
  return (
    <Section
      title={W.why.title}
      hint={W.why.hint}
      chart={<MissChart r={r} rows={rows} colors={colors} onPick={pick} />}
      table={<MissTable r={r} rows={rows} onPick={pick} />}
      below={below}
    />
  );
}

function MissChart({
  r,
  rows,
  colors,
  onPick,
}: {
  r: Results;
  rows: MissRow[];
  colors: Map<string, ModelColor>;
  onPick: (check: string, model: string) => void;
}) {
  const per = Math.max(r.models.length, 1) * 14 + 12;
  return (
    <div role="img" aria-label={W.why.chart(rows.length)}>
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
        <Tooltip cursor={{ className: "fill-muted/60" }} content={(props) => <MissTip {...props} r={r} colors={colors} />} />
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

function MissTip({ active, payload, r, colors }: Pick<TooltipContentProps<ValueType, NameType>, "active" | "payload"> & TipOf) {
  const row = active ? (payload?.[0]?.payload as MissRow | undefined) : undefined;
  if (!row) return null;
  return (
    <Tip>
      <p className="font-medium">
        {row.label} <span className="font-mono text-muted-foreground">{row.check}</span>
      </p>
      {r.models.map((m) => (
        <p key={m.key} className="flex items-center gap-1.5 font-mono tabular-nums">
          <Swatch color={colors.get(m.key) ?? "model-other"} />
          {m.name}: {row.counts[m.key] ?? 0}
        </p>
      ))}
      <p className="text-muted-foreground">{W.why.click}</p>
    </Tip>
  );
}

function MissTable({ r, rows, onPick }: { r: Results; rows: MissRow[]; onPick: (check: string, model: string) => void }) {
  return (
    <table className="w-full text-xs">
      <thead>
        <tr>
          <th className={TH}>{W.why.check}</th>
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
              {row.label} <span className="font-mono text-muted-foreground">{row.check}</span>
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

// ── Speed ───────────────────────────────────────────────────────────────────────────────────────────────────────

function SpeedChart({ r, colors }: { r: Results; colors: Map<string, ModelColor> }) {
  const rows = speedRows(r);
  const timeouts = r.models.map((m) => `${m.name} ${r.speed[m.key]?.timeouts ?? 0}`).join(" · ");
  return (
    <figure className="space-y-1">
      <div role="img" aria-label={W.speed.chart}>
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
          <Tooltip cursor={{ className: "fill-muted/60" }} content={(props) => <SpeedTip {...props} r={r} colors={colors} />} />
          {r.models.map((m) => (
            <Bar
              key={m.key}
              name={m.name}
              dataKey={(row: (typeof rows)[number]) => row.values[m.key] ?? 0}
              fill={COLOR[colors.get(m.key) ?? "model-other"]}
              radius={[0, 4, 4, 0]}
              maxBarSize={12}
              isAnimationActive={false}
            />
          ))}
        </BarChart>
      </div>
      <figcaption className="text-xs text-muted-foreground">{W.speed.timeouts(timeouts)}</figcaption>
    </figure>
  );
}

function SpeedTip({ active, payload, r, colors }: Pick<TooltipContentProps<ValueType, NameType>, "active" | "payload"> & TipOf) {
  const row = active ? (payload?.[0]?.payload as ReturnType<typeof speedRows>[number] | undefined) : undefined;
  if (!row) return null;
  return (
    <Tip>
      <p className="font-medium">{row.label}</p>
      {r.models.map((m) => (
        <p key={m.key} className="flex items-center gap-1.5 font-mono tabular-nums">
          <Swatch color={colors.get(m.key) ?? "model-other"} />
          {m.name}: {W.speed.over(secs(row.values[m.key]), r.speed[m.key]?.answers ?? 0)}
        </p>
      ))}
    </Tip>
  );
}

export function SpeedTable({ r }: { r: Results }) {
  const tokens = (n: number | null) => (n === null ? W.speed.notReported : n.toLocaleString("en"));
  const whole = (n: number) => Math.round(n).toLocaleString("en");
  return (
    <table className="w-full text-xs">
      <thead>
        <tr>
          {W.speed.head.map((h) => (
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
          return (
            <tr key={m.key} className="border-t">
              <td className="py-1 pr-3 font-mono">{m.name}</td>
              <td className={TD}>{s.answers}</td>
              <td className={TD}>{secs(s.p50)}</td>
              <td className={TD}>{secs(s.p95)}</td>
              <td className={TD}>{secs(s.mean)}</td>
              <td className={TD}>{s.timeouts}</td>
              <td className={TD}>{tokens(s.input_tokens)}</td>
              <td className={TD}>{tokens(s.output_tokens)}</td>
              <td className={TD}>
                {s.input_per_answer === null || s.output_per_answer === null ? "—" : W.speed.perAnswer(whole(s.input_per_answer), whole(s.output_per_answer))}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

// ── Trend ───────────────────────────────────────────────────────────────────────────────────────────────────────

function TrendChart({ r, colors }: { r: Results; colors: Map<string, ModelColor> }) {
  const rows = trendRows(r);
  if (rows.length === 0) return <p className="text-xs text-muted-foreground">{W.trend.none}</p>;
  return (
    <div role="img" aria-label={W.trend.chart(rows.length)}>
      <LineChart responsive data={rows} style={{ width: "100%", height: 220 }} margin={{ top: 12, right: 24, bottom: 4, left: 0 }}>
        <CartesianGrid vertical={false} strokeDasharray="2 4" className="stroke-border" />
        <XAxis dataKey="label" tick={AXIS_TICK} axisLine={{ className: "stroke-border" }} tickLine={false} padding={{ left: 24, right: 24 }} />
        <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} unit="%" width={44} tick={AXIS_TICK} axisLine={false} tickLine={false} />
        <Tooltip cursor={{ className: "stroke-border" }} content={(props) => <TrendTip {...props} r={r} colors={colors} />} />
        {(r.trend ?? []).map((s) => {
          const color = COLOR[colors.get(s.model) ?? "model-other"];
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
                // a partial point (an area with no complete session) is drawn hollow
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
      <p className="text-xs text-muted-foreground">{W.trend.hollow}</p>
    </div>
  );
}

function TrendTip({ active, payload, r, colors }: Pick<TooltipContentProps<ValueType, NameType>, "active" | "payload"> & TipOf) {
  const row = active ? (payload?.[0]?.payload as TrendRow | undefined) : undefined;
  if (!row) return null;
  return (
    <Tip>
      <p className="font-medium">{W.trend.golden(row.label)}</p>
      {(r.trend ?? []).map((s) => {
        const point = row.points[s.model];
        const name = r.models.find((m) => m.key === s.model)?.name ?? s.model;
        return (
          <p key={s.model} className="font-mono tabular-nums">
            <Swatch color={colors.get(s.model) ?? "model-other"} className="mr-1.5 align-middle" />
            {name}: {point ? `${percent(point.pass_rate)} (${point.passed}/${point.judged})` : W.trend.noComplete}
            {point?.partial && <span className="block font-sans text-warn">{W.trend.partial(point.missing)}</span>}
          </p>
        );
      })}
    </Tip>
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

// ── Layers and gates: tables ────────────────────────────────────────────────────────────────────────────────────

export function LayersAndGates({ r, parts }: { r: Results; parts: ResultsParts }) {
  const { Gates } = parts;
  return (
    <>
      <section aria-label={W.layers.label} className={cn("grid gap-3", Gates && "lg:grid-cols-2")}>
        <div className="space-y-2 rounded-xl border bg-background px-4 py-3">
          <h2 className="text-sm font-medium">{W.layers.title}</h2>
          <table className="w-full text-xs">
            <thead>
              <tr>
                <th className={TH}>{W.layers.layer}</th>
                {r.models.map((m) => (
                  <th key={m.key} className={TH}>
                    {m.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {r.layers.map((row) => (
                <tr key={row.layer} className="border-t">
                  <td className="py-1 pr-3 font-mono">{row.layer}</td>
                  {r.models.map((m) => {
                    const rates = row.models[m.key];
                    const na = rates ? notAnsweredTotal(rates.tally.not_answered) : 0;
                    return (
                      <td key={m.key} className={TD}>
                        {rates ? `${percent(rates.pass_rate)} (${rates.tally.passed ?? 0}/${rates.judged})` : "—"}
                        {na > 0 && <span className="text-muted-foreground">{W.layers.na(na)}</span>}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {Gates && <Gates results={r} />}
      </section>
      {!Gates && <TargetFigures r={r} />}
    </>
  );
}

/** The target's figures over the pass, one block per model through its renderer's `Summary`: what Results draws of
 * the system under test when the page passes no table of its own. */
export function TargetFigures({ r }: { r: Results }) {
  const { Summary } = useTarget();
  return (
    <section aria-label={W.figures.title} className="space-y-2 rounded-xl border bg-background px-4 py-3">
      <h2 className="text-sm font-medium">{W.figures.title}</h2>
      <p className="text-xs text-muted-foreground">{W.figures.hint}</p>
      <div className="grid gap-4 lg:grid-cols-2">
        {r.models.map((m) => {
          const figures = r.target?.[m.key] ?? null;
          return (
            <div key={m.key} className="min-w-0 space-y-1">
              <h3 className="font-mono text-xs font-medium">{m.name}</h3>
              {figures ? <Summary figures={figures} /> : <p className="text-xs text-muted-foreground">{W.figures.none}</p>}
            </div>
          );
        })}
      </div>
    </section>
  );
}
