"use client";

import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Line,
  LineChart,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipContentProps,
} from "recharts";
import type { NameType, ValueType } from "recharts/types/component/DefaultTooltipContent";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  anyRunning,
  areaBars,
  count,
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
  type AreaBar,
  type MissRow,
  type ModelColor,
  type ModelRef,
  type OpenAt,
  type Results,
  type TrendRow,
} from "@/lib/bench-results";
import { cn } from "@/lib/utils";
import { QueryError } from "../_components/status";
import { benchApi } from "./bench-api";
import { CodeGatesSection } from "./bench-code-gates";

/*
 * « Results » (ADR-096): one bench pass across sets, model against model. By default the latest golden pass (the
 * latest session of each golden area on its latest version); any sessions by id otherwise. Every number is the API's
 * (`GET /console/bench/results`, counted by code from the stored answers); the rows each chart draws are shaped in
 * lib/bench-results.ts. Answers are grouped by the model that answered, whatever the chat. A turn that never got its
 * chance is « not answered », out of every rate, said in a banner with its cause. Each chart has a table view; a
 * click opens the session's Score in the workbench. Colour: one per model (blue, magenta, grey for any further one),
 * verdicts in the signal colours with their labels; English only (ADR-025). « Code's gates » (TC.34a,
 * `bench-code-gates.tsx`): what code refused on the answers' way, in tables.
 */

const POLL_MS = 5000;
const AXIS_TICK = { className: "fill-muted-foreground font-mono text-xs" };
const COLOR: Record<ModelColor, string> = { "model-1": "var(--model-1)", "model-2": "var(--model-2)", "model-other": "var(--model-other)" };
const VERDICTS = [
  { key: "pass", label: "pass", fill: "var(--ok-dot)" },
  { key: "partial", label: "partial", fill: "var(--warn-dot)" },
  { key: "fail", label: "fail", fill: "var(--bad-dot)" },
  { key: "notAnswered", label: "not answered", fill: "var(--dot-off)" },
] as const;

export function BenchResults({ onOpen }: { onOpen: (at: OpenAt) => void }) {
  const [given, setGiven] = useState<number[] | null>(null);
  const results = useQuery({
    queryKey: ["bench", "results", given],
    queryFn: () => benchApi.results(given),
    refetchInterval: (q) => (q.state.data && anyRunning(q.state.data) ? POLL_MS : false),
    placeholderData: (previous) => previous,
  });
  const r = results.data;
  return (
    <div className="space-y-4">
      <SelectionBar results={r} given={given} onGiven={setGiven} />
      {results.error && <QueryError error={results.error} />}
      {!r && results.isPending && <Skeleton className="h-64" />}
      {r && <Body r={r} onOpen={onOpen} />}
    </div>
  );
}

function Body({ r, onOpen }: { r: Results; onOpen: (at: OpenAt) => void }) {
  const setOf = new Map(r.selection.sessions.map((s) => [s.session_id, s.set_id]));
  const open = (session: number, question: string | null = null) => {
    const setId = setOf.get(session);
    if (setId) onOpen({ setId, session, question });
  };
  if (r.models.length === 0) {
    return (
      <p className="rounded-md border px-3 py-6 text-center text-sm text-muted-foreground">
        {r.selection.sessions.length === 0
          ? "No session to read. Resolve the golden sets, launch them from the workbench (or make eval-assistant SET=golden), then come back."
          : "These sessions hold no answer yet: launch them from the workbench."}
      </p>
    );
  }
  const colors = modelColors(r.models);
  return (
    <>
      <Banners r={r} />
      <Tiles r={r} />
      <ModelLegend models={r.models} colors={colors} />
      <Section
        title="By area"
        hint="Each area's session, one bar per model: code's verdicts, and the turns that were not answered. Click a bar to open the session's Score."
        chart={<AreaChart r={r} onOpen={open} />}
        table={<AreaTable r={r} onOpen={open} />}
      />
      <WhyMissed r={r} colors={colors} onOpen={open} />
      <CodeGatesSection r={r} onOpen={open} />
      <Section
        title="Speed"
        hint="Seconds per answer, from every answered turn of the pass together (never an average of per-session figures)."
        chart={<SpeedChart r={r} colors={colors} />}
        table={<SpeedTable r={r} />}
      />
      <Section
        title="Trend"
        hint={r.trend_note ?? "Pass rate per golden version, from the latest complete session of each area."}
        chart={<TrendChart r={r} colors={colors} />}
        table={<TrendTable r={r} />}
      />
      <LayersAndGates r={r} />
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
          Latest golden pass
        </Button>
        <form
          className="flex items-center gap-1.5"
          onSubmit={(e) => {
            e.preventDefault();
            if (parsed?.length) onGiven(parsed);
          }}
        >
          <label htmlFor="results-sessions" className="text-xs text-muted-foreground">
            or sessions
          </label>
          <Input
            id="results-sessions"
            className="h-7 w-56 font-mono text-xs"
            placeholder="112, 113, 114"
            value={draft}
            aria-invalid={refused}
            onChange={(e) => setDraft(e.target.value)}
          />
          <Button size="sm" variant="outline" type="submit" disabled={!parsed?.length}>
            Read
          </Button>
          {results && results.selection.sessions.length > 0 && (
            <Button
              size="sm"
              variant="ghost"
              type="button"
              onClick={() => setDraft(results.selection.sessions.map((s) => s.session_id).join(", "))}
            >
              Edit this selection
            </Button>
          )}
        </form>
        {refused && <span className="text-xs text-bad">Session ids only, separated by commas or spaces.</span>}
      </div>
      {results && <p className="text-xs text-muted-foreground">{sourceLine(results)}</p>}
    </div>
  );
}

function Banners({ r }: { r: Results }) {
  const unanswered = unansweredLine(r);
  const missing = incompleteLines(r);
  if (r.complete || (!unanswered && missing.length === 0)) return null;
  return (
    <div role="status" className="space-y-0.5 rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
      <p className="font-medium">Incomplete pass: the rates read only what was answered.</p>
      {unanswered && <p>{unanswered}.</p>}
      {missing.map((line) => (
        <p key={line}>{line}.</p>
      ))}
    </div>
  );
}

// ── The headline ────────────────────────────────────────────────────────────────────────────────────────────────

function Tiles({ r }: { r: Results }) {
  return (
    <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3" aria-label="Each model over the pass">
      {tiles(r).map((t) => (
        <li key={t.key} className="space-y-2 rounded-xl border bg-background px-4 py-3">
          <p className="flex items-center gap-2 text-sm font-medium">
            <Swatch color={t.color} />
            <span className="truncate" title={t.key}>
              {t.name}
            </span>
            <span className="font-mono text-[10px] text-muted-foreground">{t.provider}</span>
          </p>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
            <Stat label="pass rate" value={t.passRate} note={t.passLine} />
            <Stat label="answered" value={t.answered} note={t.notAnswered ? `${t.notAnswered} not answered` : "every turn"} />
            <Stat label="median" value={t.median} note="seconds per answer" />
            <Stat label="tokens" value={t.tokens.split(" per ")[0]} note={t.tokens.includes(" per ") ? "per answer" : ""} />
          </dl>
        </li>
      ))}
    </ul>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-mono text-lg leading-tight tabular-nums">{value}</dd>
      {note && <dd className="text-muted-foreground">{note}</dd>}
    </div>
  );
}

function Swatch({ color, className }: { color: ModelColor; className?: string }) {
  return <span aria-hidden className={cn("inline-block size-2.5 shrink-0 rounded-sm", className)} style={{ background: COLOR[color] }} />;
}

function ModelLegend({ models, colors }: { models: ModelRef[]; colors: Map<string, ModelColor> }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground" aria-label="Models">
      {models.map((m) => (
        <li key={m.key} className="flex items-center gap-1.5">
          <Swatch color={colors.get(m.key) ?? "model-other"} />
          {m.name}
          {m.toolsets.length > 0 && <span className="font-mono text-[10px]">tools {m.toolsets.join(", ")}</span>}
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
        <div role="group" aria-label={`${title}: view`} className="flex gap-1">
          {(["chart", "table"] as const).map((v) => (
            <Button key={v} size="xs" variant="ghost" aria-pressed={view === v} className={cn(view === v && "bg-muted")} onClick={() => setView(v)}>
              {v}
            </Button>
          ))}
        </div>
      </header>
      {view === "chart" ? chart : <div className="max-h-[60dvh] overflow-auto">{table}</div>}
      {below}
    </section>
  );
}

const TH = "py-1 pr-3 text-left font-normal text-muted-foreground";
const TD = "py-1 pr-3 font-mono tabular-nums";

function Tip({ children }: { children: ReactNode }) {
  return <div className="max-w-80 space-y-0.5 rounded-md border bg-popover px-3 py-2 text-xs shadow-sm">{children}</div>;
}

// ── By area ─────────────────────────────────────────────────────────────────────────────────────────────────────

const ROW_PX = 26;

function AreaChart({ r, onOpen }: { r: Results; onOpen: (session: number) => void }) {
  const bars = areaBars(r);
  const byId = new Map(bars.map((b) => [b.id, b]));
  // the direct label rides on a hair of a bar at the stack's end: Recharts draws no label on a bar of no size
  const data = bars.map((b) => ({ ...b, end: 0.0001 }));
  // whole-answer ticks up to the longest bar (the hair would push an automatic domain to the next round number)
  const most = Math.max(1, ...bars.map((b) => b.pass + b.partial + b.fail + b.notAnswered));
  const step = Math.max(1, Math.ceil(most / 4));
  const ticks = Array.from({ length: Math.floor(most / step) + 1 }, (_, i) => i * step);
  return (
    <figure className="space-y-2">
      <VerdictLegend />
      <div role="img" aria-label={`Code's verdicts per area and model, ${bars.length} bars; the table view lists them`}>
        <BarChart
          responsive
          layout="vertical"
          data={data}
          style={{ width: "100%", height: bars.length * ROW_PX + 32 }}
          margin={{ top: 4, right: 210, bottom: 4, left: 8 }}
          barCategoryGap={4}
        >
          <CartesianGrid horizontal={false} strokeDasharray="2 4" className="stroke-border" />
          <XAxis type="number" domain={[0, most + 0.001]} ticks={ticks} tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <YAxis
            type="category"
            dataKey="id"
            width={250}
            axisLine={false}
            tickLine={false}
            interval={0}
            tick={(props: { x: number | string; y: number | string; payload: { value: unknown } }) => (
              <AreaTick x={Number(props.x)} y={Number(props.y)} bar={byId.get(String(props.payload.value))} />
            )}
          />
          <Tooltip cursor={{ className: "fill-muted/60" }} content={(props) => <AreaTip {...props} />} />
          {VERDICTS.map((v) => (
            <Bar
              key={v.key}
              dataKey={v.key}
              stackId="v"
              fill={v.fill}
              stroke="var(--background)"
              strokeWidth={1}
              isAnimationActive={false}
              className="cursor-pointer"
              onClick={(entry) => onOpen((entry as unknown as { payload: AreaBar }).payload.sessionId)}
            />
          ))}
          <Bar dataKey="end" stackId="v" fill="transparent" isAnimationActive={false}>
            <LabelList
              dataKey="label"
              content={(props) => (
                // a plain <text>: Recharts' own label wraps when the bar ends near the plot's edge
                <text
                  x={Number(props.x) + Number(props.width) + 6}
                  y={Number(props.y) + Number(props.height) / 2}
                  dy={4}
                  className="fill-muted-foreground font-mono text-xs"
                >
                  {String(props.value)}
                </text>
              )}
            />
          </Bar>
        </BarChart>
      </div>
    </figure>
  );
}

function AreaTick({ x, y, bar }: { x: number; y: number; bar: AreaBar | undefined }) {
  if (!bar) return null;
  return (
    <g transform={`translate(${x},${y})`}>
      {bar.first && (
        <text x={-238} dy={-1} textAnchor="start" className="fill-foreground text-xs" lang="fr">
          {bar.area.length > 22 ? `${bar.area.slice(0, 21)}…` : bar.area}
        </text>
      )}
      <text dx={-6} dy={4} textAnchor="end" className="fill-muted-foreground font-mono text-[11px]">
        {bar.name.length > 26 ? `${bar.name.slice(0, 25)}…` : bar.name}
      </text>
    </g>
  );
}

function AreaTip({ active, payload }: Pick<TooltipContentProps<ValueType, NameType>, "active" | "payload">) {
  const bar = active ? (payload?.[0]?.payload as AreaBar | undefined) : undefined;
  if (!bar) return null;
  return (
    <Tip>
      <p className="font-medium">
        <span lang="fr">{bar.area}</span> · {bar.name}
      </p>
      <p className="font-mono tabular-nums">
        ✓ {bar.pass} · ~ {bar.partial} · ✗ {bar.fail} · {bar.notAnswered} not answered
        {bar.running ? ` · ${bar.running} running` : ""}
        {bar.unchecked ? ` · ${bar.unchecked} for you to judge` : ""}
      </p>
      <p className="text-muted-foreground">
        pass rate {percent(bar.passRate)} of {bar.judged} judged · session #{bar.sessionId} · click to open its Score
      </p>
    </Tip>
  );
}

function VerdictLegend() {
  return (
    <ul className="flex flex-wrap gap-x-4 text-xs text-muted-foreground" aria-label="Verdicts">
      {VERDICTS.map((v) => (
        <li key={v.key} className="flex items-center gap-1.5">
          <span aria-hidden className="inline-block size-2.5 rounded-sm" style={{ background: v.fill }} />
          {v.label}
        </li>
      ))}
    </ul>
  );
}

function AreaTable({ r, onOpen }: { r: Results; onOpen: (session: number) => void }) {
  return (
    <table className="w-full text-xs">
      <thead>
        <tr>
          {["Area", "Model", "Pass", "Partial", "Fail", "Not answered", "Pass rate", "Session"].map((h) => (
            <th key={h} className={TH}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {areaBars(r).map((b) => (
          <tr key={b.id} className="border-t">
            <td className="py-1 pr-3" lang="fr">
              {b.first ? b.area : ""}
            </td>
            <td className="py-1 pr-3 font-mono">{b.name}</td>
            <td className={TD}>{b.pass}</td>
            <td className={TD}>{b.partial}</td>
            <td className={TD}>{b.fail}</td>
            <td className={TD}>{b.notAnswered}</td>
            <td className={TD}>
              {percent(b.passRate)} <span className="text-muted-foreground">of {b.judged}</span>
            </td>
            <td className="py-1 pr-3">
              <Button size="xs" variant="link" className="h-auto p-0 font-mono" onClick={() => onOpen(b.sessionId)}>
                #{b.sessionId}
              </Button>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

// ── Why it missed ───────────────────────────────────────────────────────────────────────────────────────────────

function WhyMissed({
  r,
  colors,
  onOpen,
}: {
  r: Results;
  colors: Map<string, ModelColor>;
  onOpen: (session: number, question: string | null) => void;
}) {
  const rows = missRows(r);
  const [chosen, setChosen] = useState<{ check: string; model: string } | null>(null);
  const row = chosen && rows.find((x) => x.check === chosen.check);
  const listed = row && chosen ? (row.questions[chosen.model] ?? []) : [];
  const nameOf = (key: string) => r.models.find((m) => m.key === key)?.name ?? key;
  const below =
    row && chosen ? (
      <div className="space-y-1 border-t pt-2 text-xs">
        <p className="flex items-center gap-2">
          <span className="font-medium">
            {nameOf(chosen.model)} · {row.label}: {count(listed.length, "answer")}
          </span>
          <Button size="xs" variant="ghost" onClick={() => setChosen(null)}>
            close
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
      <section aria-label="Why it missed" className="rounded-xl border bg-background px-4 py-3 text-xs text-muted-foreground">
        <h2 className="text-sm font-medium text-foreground">Why it missed</h2>
        No failed check: every judged answer passed.
      </section>
    );
  }
  const pick = (check: string, model: string) => setChosen({ check, model });
  return (
    <Section
      title="Why it missed"
      hint="The checks that failed in fail and partial answers, per model. Click a bar to list the questions; each opens its session's Score."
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
    <div role="img" aria-label={`Failed checks per model, ${rows.length} checks; the table view lists them`}>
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
  return (
    <Tip>
      <p className="font-medium">
        {row.label} <span className="font-mono text-muted-foreground">{row.check}</span>
      </p>
      {r.models.map((m) => (
        <p key={m.key} className="font-mono tabular-nums">
          {m.name}: {row.counts[m.key] ?? 0}
        </p>
      ))}
      <p className="text-muted-foreground">click a bar to list its questions</p>
    </Tip>
  );
}

function MissTable({ r, rows, onPick }: { r: Results; rows: MissRow[]; onPick: (check: string, model: string) => void }) {
  return (
    <table className="w-full text-xs">
      <thead>
        <tr>
          <th className={TH}>Check</th>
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
      <div role="img" aria-label="Median and p95 seconds per answer, per model; the table view lists them">
        <BarChart
          responsive
          layout="vertical"
          data={rows}
          style={{ width: "100%", height: rows.length * (r.models.length * 16 + 16) + 40 }}
          margin={{ top: 4, right: 40, bottom: 16, left: 8 }}
          barGap={2}
        >
          <CartesianGrid horizontal={false} strokeDasharray="2 4" className="stroke-border" />
          <XAxis
            type="number"
            tick={AXIS_TICK}
            axisLine={false}
            tickLine={false}
            unit=" s"
          />
          <YAxis type="category" dataKey="label" width={110} tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <Tooltip cursor={{ className: "fill-muted/60" }} content={(props) => <SpeedTip {...props} r={r} />} />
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
      <figcaption className="text-xs text-muted-foreground">Timeouts (not answered, out of the figures): {timeouts}</figcaption>
    </figure>
  );
}

function SpeedTip({ active, payload, r }: Pick<TooltipContentProps<ValueType, NameType>, "active" | "payload"> & { r: Results }) {
  const row = active ? (payload?.[0]?.payload as ReturnType<typeof speedRows>[number] | undefined) : undefined;
  if (!row) return null;
  return (
    <Tip>
      <p className="font-medium">{row.label}</p>
      {r.models.map((m) => (
        <p key={m.key} className="font-mono tabular-nums">
          {m.name}: {secs(row.values[m.key])} over {r.speed[m.key]?.answers ?? 0} answers
        </p>
      ))}
    </Tip>
  );
}

function SpeedTable({ r }: { r: Results }) {
  const tokens = (n: number | null) => (n === null ? "not reported" : n.toLocaleString("en"));
  return (
    <table className="w-full text-xs">
      <thead>
        <tr>
          {["Model", "Answers", "p50", "p95", "Mean", "Timeouts", "Tokens in", "Tokens out", "Per answer"].map((h) => (
            <th key={h} className={TH}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {r.models.map((m) => {
          const s = r.speed[m.key];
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
                {s.input_per_answer === null || s.output_per_answer === null
                  ? "—"
                  : `${Math.round(s.input_per_answer).toLocaleString("en")} in · ${Math.round(s.output_per_answer).toLocaleString("en")} out`}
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
  if (rows.length === 0) return <p className="text-xs text-muted-foreground">No version of the golden source has a complete session yet.</p>;
  return (
    <div role="img" aria-label={`Pass rate per golden version, ${rows.length} versions; the table view lists them`}>
      <LineChart responsive data={rows} style={{ width: "100%", height: 220 }} margin={{ top: 12, right: 24, bottom: 4, left: 0 }}>
        <CartesianGrid vertical={false} strokeDasharray="2 4" className="stroke-border" />
        <XAxis dataKey="label" tick={AXIS_TICK} axisLine={{ className: "stroke-border" }} tickLine={false} padding={{ left: 24, right: 24 }} />
        <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} unit="%" width={44} tick={AXIS_TICK} axisLine={false} tickLine={false} />
        <Tooltip cursor={{ className: "stroke-border" }} content={(props) => <TrendTip {...props} r={r} />} />
        {r.trend.map((s) => {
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
      <p className="text-xs text-muted-foreground">A hollow point is partial: an area had no complete session of that model at that version.</p>
    </div>
  );
}

function TrendTip({ active, payload, r }: Pick<TooltipContentProps<ValueType, NameType>, "active" | "payload"> & { r: Results }) {
  const row = active ? (payload?.[0]?.payload as TrendRow | undefined) : undefined;
  if (!row) return null;
  return (
    <Tip>
      <p className="font-medium">golden {row.label}</p>
      {r.trend.map((s) => {
        const point = row.points[s.model];
        const name = r.models.find((m) => m.key === s.model)?.name ?? s.model;
        return (
          <p key={s.model} className="font-mono tabular-nums">
            {name}: {point ? `${percent(point.pass_rate)} (${point.passed}/${point.judged})` : "no complete session"}
            {point?.partial && <span className="block font-sans text-warn">partial: no {point.missing.join(", ")}</span>}
          </p>
        );
      })}
    </Tip>
  );
}

function TrendTable({ r }: { r: Results }) {
  const rows = trendRows(r);
  return (
    <table className="w-full text-xs">
      <thead>
        <tr>
          <th className={TH}>Version</th>
          {r.trend.map((s) => (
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
            {r.trend.map((s) => {
              const point = row.points[s.model];
              return (
                <td key={s.model} className={TD}>
                  {point ? `${percent(point.pass_rate)} (${point.passed}/${point.judged})` : "—"}
                  {point && <span className="block font-sans text-muted-foreground">sessions {point.sessions.map((id) => `#${id}`).join(", ")}</span>}
                  {point?.partial && <span className="block font-sans text-warn">partial: no {point.missing.join(", ")}</span>}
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

function LayersAndGates({ r }: { r: Results }) {
  return (
    <section aria-label="Layers and gates" className="grid gap-3 lg:grid-cols-2">
      <div className="space-y-2 rounded-xl border bg-background px-4 py-3">
        <h2 className="text-sm font-medium">By layer</h2>
        <table className="w-full text-xs">
          <thead>
            <tr>
              <th className={TH}>Layer</th>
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
                      {rates ? `${percent(rates.pass_rate)} (${rates.tally.passed}/${rates.judged})` : "—"}
                      {na > 0 && <span className="text-muted-foreground"> · {na} n/a</span>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="space-y-2 rounded-xl border bg-background px-4 py-3">
        <h2 className="text-sm font-medium">Gates</h2>
        <p className="text-xs text-muted-foreground">The eval&apos;s gates, on each model&apos;s answered turns of the whole pass.</p>
        <table className="w-full text-xs">
          <thead>
            <tr>
              <th className={TH}>Gate</th>
              {r.models.map((m) => (
                <th key={m.key} className={TH}>
                  {m.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(r.gates[r.models[0]?.key] ?? []).map((g) => (
              <tr key={g.name} className="border-t">
                <td className="py-1 pr-3">
                  {g.name} <span className="text-muted-foreground">({g.threshold})</span>
                </td>
                {r.models.map((m) => {
                  const mine = r.gates[m.key]?.find((x) => x.name === g.name);
                  return (
                    <td key={m.key} className={cn(TD, mine?.ok === false && "text-bad", mine?.ok === true && "text-ok")}>
                      {mine ? `${mine.ok === null ? "–" : mine.ok ? "✓" : "✗"} ${mine.value}` : "—"}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
