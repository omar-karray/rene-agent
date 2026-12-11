"use client";

import { skipToken, useQueries, useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { Fragment, useState, type ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, LabelList, Tooltip, XAxis, YAxis, type TooltipContentProps } from "recharts";
import type { NameType, ValueType } from "recharts/types/component/DefaultTooltipContent";
import { QueryError } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { gradeParts, type GradeStep, type ModelColor, type OpenAt } from "@/lib/bench-results";
import {
  SIDE_KEYS,
  changedIn,
  chartRows,
  diffLine,
  groupDiff,
  parseSide,
  rate,
  sessionsOf,
  sideColors,
  sideVerdicts,
  tallyLine,
  verdictsLine,
  versusArgs,
  type Cell,
  type ChartRow,
  type Group,
  type SideKey,
  type Versus,
  type VersusMode,
  type VersusQuestion,
} from "@/lib/bench-versus";
import { cn } from "@/lib/utils";
import { benchApi, type Turn, type Turns } from "../api";
import { BENCH } from "../dictionary";
import { GradeIcon, GradeLine } from "../grading/grade-icon";
import { useTarget } from "../target";
import { AXIS_TICK, COLOR, Swatch, TD, TH, VERDICT_TONE } from "./chart-kit";
import { resultsApi } from "./client";
import { SidePicker } from "./session-picker";
import type { ResultsParts } from "./target-parts";
import { ActionHint } from "../action-hint";

/*
 * « Results », the comparison (TC.34 part 8; owner: « pro, a pleasure to compare the two and see everything… do not
 * overcomplicate »). Three blocks, then the side panel:
 *
 * 1. **What to compare**: model against model over the selection at the top of Results (one selection drives the whole
 *    tab, no picker here); or two sessions, each of any set, picked by its name, model or description (ADR-120: a
 *    session is one model, so a side is one session: before and after a prompt, another model, another tool set).
 * 2. **One line**: each side's pass, partial, fail, the PO's grades, and the difference (« +5 pass, −3 fail »).
 * 3. **One chart**: per area (per layer within one set), two thin bars, each side's pass rate, in the two models'
 *    tokens (`--model-1`, `--model-2`, by provider as everywhere in Results), one axis, a recessive grid, the rate at
 *    each bar's end in text ink; its table view lists the same numbers. Hover: the area, each side's tally, the
 *    difference, the questions whose verdicts differ. A click on a bar or a row opens the side panel.
 * 4. **What changed, with the target's figures**: the questions whose verdicts differ (drops first), each a neutral
 *    chip « q02 · A partial / B pass » opening the side panel on it (two sides, not a before and an after: no arrow);
 *    per side, what the system under test reports (René: each tool and how it ran, the intent's routes, what code
 *    refused on the way), drawn by its renderer.
 * 5. **The side panel**, to debug: each question of the area, the two sides side by side: code's verdict and its
 *    reasons, the PO's grade beside it (never merged), the answer (short, unfolds), the trace (the target's own,
 *    unfolded); one click opens the answer in its session.
 *
 * Text wears text inks, never a series colour; verdicts keep the signal colours on their word only, never on the chip
 * or row that holds them.
 */

const W = BENCH.results.versus;
const ROW_PX = 34;

type Sides = { a: number; b: number } | null;
type Colors = Record<SideKey, ModelColor>;

/** `given`: the selection at the top of Results (null: the latest golden pass), what model against model reads. */
export function VersusSection({
  given,
  sides: initial = null,
  scale,
  parts = {},
  onOpen,
}: {
  given: number[] | null;
  /** Two sessions to open on (a link's `?a=7&b=9`). */
  sides?: Sides;
  scale: readonly GradeStep[];
  parts?: ResultsParts;
  onOpen: (at: OpenAt) => void;
}) {
  const [mode, setMode] = useState<VersusMode>(initial ? "runs" : "models");
  const [sides, setSides] = useState<Sides>(initial);
  const args = versusArgs(mode, given, sides);
  const versus = useQuery({
    queryKey: ["bench", "versus", args],
    queryFn: args ? () => resultsApi.compare(args) : skipToken, // two sessions, not compared yet: nothing to ask
    placeholderData: (previous) => previous,
  });
  const [panel, setPanel] = useState<{ group: string; focus: string | null } | null>(null);
  const v = args ? versus.data : undefined; // never the other mode's answer, kept as placeholder
  const open = (group: string, focus: string | null = null) => setPanel({ group, focus });
  const colors = v ? sideColors(v.sides) : null;
  return (
    <section aria-label={W.title} className="space-y-3 rounded-xl border bg-background px-4 py-3">
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 className="text-sm font-medium">{W.title}</h2>
        <p className="min-w-0 flex-1 text-xs text-muted-foreground">{W.hint}</p>
      </header>
      <Picker mode={mode} onMode={setMode} sides={sides} onSides={setSides} />
      {args && versus.error && <QueryError error={versus.error} />}
      {args && !v && versus.isPending && <Skeleton className="h-48" />}
      {!args && <p className="text-xs text-muted-foreground">{W.pickSides}</p>}
      {v && colors && <Compared v={v} colors={colors} scale={scale} parts={parts} panel={panel} onPanel={open} onClose={() => setPanel(null)} onOpen={onOpen} />}
    </section>
  );
}

/** What two sides compared show: the line, the chart, what changed, the target's figures, the side panel. */
export function Compared({
  v,
  colors,
  scale,
  parts,
  panel,
  onPanel,
  onClose,
  onOpen,
}: {
  v: Versus;
  colors: Colors;
  scale: readonly GradeStep[];
  parts: ResultsParts;
  panel: { group: string; focus: string | null } | null;
  onPanel: (group: string, focus?: string | null) => void;
  onClose: () => void;
  onOpen: (at: OpenAt) => void;
}) {
  const { VersusTools } = parts;
  return (
    <>
      <SummaryLine v={v} colors={colors} scale={scale} />
      {v.groups.length === 0 ? <p className="text-xs text-muted-foreground">{W.nothing}</p> : <ChartOrTable v={v} colors={colors} onGroup={(g) => onPanel(g)} />}
      <Changed colors={colors} v={v} onPick={(q) => onPanel(q.group, q.key)} />
      {VersusTools ? <VersusTools versus={v} sideName={(k) => <SideName v={v} side={k} colors={colors} />} /> : <SideFigures v={v} colors={colors} />}
      <DebugPanel v={v} colors={colors} scale={scale} panel={panel} onClose={onClose} onOpen={onOpen} />
    </>
  );
}

// ── 1. What to compare ─────────────────────────────────────────────────────────────────────────────────────────

function Picker({
  mode,
  onMode,
  sides,
  onSides,
}: {
  mode: VersusMode;
  onMode: (next: VersusMode) => void;
  sides: Sides;
  onSides: (next: Sides) => void;
}) {
  const [a, setA] = useState(sides ? String(sides.a) : "");
  const [b, setB] = useState(sides ? String(sides.b) : "");
  const pa = parseSide(a);
  const pb = parseSide(b);
  const refused = (a.trim() !== "" && pa === null) || (b.trim() !== "" && pb === null);
  // Each side: typed, or picked (set, session), the picker writing the same id into the field.
  const field = (id: string, value: string, set: (s: string) => void, side: "A" | "B") => (
    <span className="flex items-center gap-1.5">
      <label className="flex items-center gap-1.5" htmlFor={id}>
        <span className="text-muted-foreground">{W.side(side)}</span>
        <Input id={id} className="h-7 w-28 font-mono text-xs" placeholder={W.sidePlaceholder} value={value} onChange={(e) => set(e.target.value)} />
      </label>
      <SidePicker side={side} onPick={set} />
    </span>
  );
  const tab = (to: VersusMode, label: string) => (
    <Button size="sm" variant="outline" aria-pressed={mode === to} className={cn(mode === to && "bg-muted")} onClick={() => onMode(to)}>
      {label}
    </Button>
  );
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs">
      {tab("models", W.models)}
      {tab("runs", W.sessions)}
      {mode === "runs" && (
        <>
          <form
            className="flex flex-wrap items-center gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (pa !== null && pb !== null) onSides({ a: pa, b: pb });
            }}
          >
            {field("versus-a", a, setA, "A")}
            {field("versus-b", b, setB, "B")}
            <Button size="sm" variant="outline" type="submit" disabled={pa === null || pb === null}>
              {W.compare}
            </Button>
          </form>
          <span className={cn("text-muted-foreground", refused && "text-bad")}>{W.sideHint}</span>
        </>
      )}
    </div>
  );
}

// ── 2. The line ────────────────────────────────────────────────────────────────────────────────────────────────

/** A side by its session's name (or its model, model against model), its description and models in the title. */
function SideName({ v, side, colors }: { v: Versus; side: SideKey; colors: Colors }) {
  const s = v.sides.find((x) => x.key === side);
  const title = [s?.models.join(", "), s?.description, s?.variants.length ? BENCH.results.variants(s.variants) : null].filter(Boolean).join(" · ");
  return (
    <span className="inline-flex min-w-0 items-center gap-1.5">
      <Swatch color={colors[side]} />
      <span className="truncate font-mono" title={title}>
        {s?.label ?? side.toUpperCase()}
      </span>
    </span>
  );
}

/** A question's two verdicts, « A partial / B pass »: each side's dot and letter, each verdict word in its signal
 * colour; the container stays neutral. Two sides are not a before and an after: never an arrow. */
function Verdicts({ q, colors }: { q: VersusQuestion; colors: Colors }) {
  return (
    <ActionHint hint={verdictsLine(q)}>
      <span className="inline-flex items-center gap-1 font-mono">
        {sideVerdicts(q).map(({ side, verdict }, i) => (
          <Fragment key={side}>
            {i > 0 && <span className="text-muted-foreground">/</span>}
            <span className="inline-flex items-center gap-1">
              <Swatch color={colors[side]} />
              {side.toUpperCase()}
              <span className={verdict ? VERDICT_TONE[verdict] : "text-muted-foreground"}>{verdict ?? "—"}</span>
            </span>
          </Fragment>
        ))}
      </span>
    </ActionHint>
  );
}

function SummaryLine({ v, colors, scale }: { v: Versus; colors: Colors; scale: readonly GradeStep[] }) {
  return (
    <div className="space-y-0.5 text-xs">
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 tabular-nums" aria-label={W.line}>
        {SIDE_KEYS.map((k) => (
          <span key={k} className="flex items-center gap-1.5">
            <span className="text-muted-foreground">{k.toUpperCase()}</span>
            <SideName v={v} side={k} colors={colors} />
            <span>{tallyLine(v.totals[k])}</span>
            <span className="text-muted-foreground">({rate(v.totals[k])})</span>
          </span>
        ))}
        <span className="font-medium">{W.against(diffLine(v.diff))}</span>
      </p>
      <p className="flex flex-wrap gap-x-4 gap-y-1 tabular-nums" aria-label={W.grades}>
        {SIDE_KEYS.map((k) => (
          <span key={k} className="flex items-center gap-1.5">
            <span className="text-muted-foreground">{k.toUpperCase()}</span>
            <GradeLine parts={gradeParts(v.totals[k].grades, scale)} none={BENCH.common.notGraded} />
          </span>
        ))}
      </p>
      <p className="text-muted-foreground">{W.source(v.line, v.group_by)}</p>
    </div>
  );
}

// ── 3. The chart, or its table ─────────────────────────────────────────────────────────────────────────────────

function ChartOrTable({ v, colors, onGroup }: { v: Versus; colors: Colors; onGroup: (group: string) => void }) {
  const [view, setView] = useState<"chart" | "table">("chart");
  return (
    <figure className="space-y-2">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
        <ul className="flex flex-wrap gap-x-4 gap-y-1" aria-label={W.sides}>
          {SIDE_KEYS.map((k) => (
            <li key={k}>
              <SideName v={v} side={k} colors={colors} />
            </li>
          ))}
        </ul>
        <span className="flex-1 text-muted-foreground">{W.rateOf(v.group_by)}</span>
        <div role="group" aria-label={BENCH.results.viewOf(W.title)} className="flex gap-1">
          {(["chart", "table"] as const).map((x) => (
            <Button key={x} size="xs" variant="ghost" aria-pressed={view === x} className={cn(view === x && "bg-muted")} onClick={() => setView(x)}>
              {BENCH.results.view[x]}
            </Button>
          ))}
        </div>
      </div>
      {view === "chart" ? <VersusChart v={v} colors={colors} onGroup={onGroup} /> : <VersusTable v={v} onGroup={onGroup} />}
    </figure>
  );
}

function VersusChart({ v, colors, onGroup }: { v: Versus; colors: Colors; onGroup: (group: string) => void }) {
  const rows = chartRows(v);
  const pick = (entry: unknown) => onGroup((entry as { payload: ChartRow }).payload.name);
  return (
    <div role="img" aria-label={W.chart(v.group_by, rows.length)}>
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
          tick={(props: { x: number | string; y: number | string; payload: { value: unknown } }) => (
            <text x={Number(props.x) - 6} y={Number(props.y)} dy={4} textAnchor="end" className="fill-foreground text-xs" lang="fr">
              {String(props.payload.value).length > 26 ? `${String(props.payload.value).slice(0, 25)}…` : String(props.payload.value)}
            </text>
          )}
        />
        <Tooltip cursor={{ className: "fill-muted/60" }} content={(props) => <VersusTip {...props} v={v} colors={colors} />} />
        {SIDE_KEYS.map((k) => (
          <Bar
            key={k}
            dataKey={k}
            name={v.sides.find((s) => s.key === k)?.label ?? k}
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

function VersusTip({ active, payload, v, colors }: Pick<TooltipContentProps<ValueType, NameType>, "active" | "payload"> & { v: Versus; colors: Colors }) {
  const row = active ? (payload?.[0]?.payload as ChartRow | undefined) : undefined;
  if (!row) return null;
  const changed = changedIn(row.group);
  return (
    <div className="max-w-96 space-y-1 rounded-md border bg-popover px-3 py-2 text-xs shadow-sm">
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
          <span className="font-sans text-muted-foreground">{W.differ}</span>
          {changed.slice(0, 8).map((q, i) => (
            <Fragment key={q.key}>
              {i > 0 && " · "}
              {q.label} <Verdicts q={q} colors={colors} />
            </Fragment>
          ))}
          {changed.length > 8 && W.more(changed.length - 8)}
        </p>
      ) : (
        <p className="text-muted-foreground">{W.unchanged}</p>
      )}
      <p className="text-muted-foreground">{W.clickFor}</p>
    </div>
  );
}

function VersusTable({ v, onGroup }: { v: Versus; onGroup: (group: string) => void }) {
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
            <tr key={g.name} className="cursor-pointer border-t hover:bg-muted/40" onClick={() => onGroup(g.name)}>
              <td className="py-1 pr-3" lang="fr">
                <Button size="xs" variant="link" className="h-auto p-0">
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

// ── 4. What changed, with the target's figures ─────────────────────────────────────────────────────────────────

function Changed({ v, colors, onPick }: { v: Versus; colors: Colors; onPick: (q: VersusQuestion) => void }) {
  return (
    <div className="space-y-1 border-t pt-2 text-xs">
      <h3 className="font-medium">{W.changed}</h3>
      {v.changed.length === 0 ? (
        <p className="text-muted-foreground">{W.noChange}</p>
      ) : (
        <ul className="flex flex-wrap gap-1.5" aria-label={W.changedList}>
          {v.changed.map((q) => (
            <li key={q.key}>
              <ActionHint hint={q.text}>
                <Button size="xs" variant="outline" className="font-mono" onClick={() => onPick(q)}>
                  {q.label}
                  <span className="text-muted-foreground">·</span>
                  <Verdicts q={q} colors={colors} />
                  <span lang="fr" className="font-sans text-muted-foreground">
                    {q.group}
                  </span>
                </Button>
              </ActionHint>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** Each side's target figures through its renderer's `Summary`, when the page passes no table of its own. */
function SideFigures({ v, colors }: { v: Versus; colors: Colors }) {
  const { Summary } = useTarget();
  return (
    <div className="space-y-2 border-t pt-2 text-xs">
      <h3 className="font-medium">{W.figures}</h3>
      <div className="grid gap-4 md:grid-cols-2">
        {SIDE_KEYS.map((k) => (
          <div key={k} className="min-w-0 space-y-1">
            <SideName v={v} side={k} colors={colors} />
            <Summary figures={v.target[k] ?? null} />
          </div>
        ))}
      </div>
    </div>
  );
}

// ── 5. The side panel: each answer, its trace ──────────────────────────────────────────────────────────────────

function DebugPanel({
  v,
  colors,
  scale,
  panel,
  onClose,
  onOpen,
}: {
  v: Versus;
  colors: Colors;
  scale: readonly GradeStep[];
  panel: { group: string; focus: string | null } | null;
  onClose: () => void;
  onOpen: (at: OpenAt) => void;
}) {
  const group = panel ? (v.groups.find((g) => g.name === panel.group) ?? null) : null;
  return (
    <Sheet open={group !== null} onOpenChange={(o) => !o && onClose()}>
      <SheetContent side="right" className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-5xl">
        {group && <PanelBody v={v} colors={colors} scale={scale} group={group} focus={panel?.focus ?? null} onOpen={onOpen} />}
      </SheetContent>
    </Sheet>
  );
}

function PanelBody({
  v,
  colors,
  scale,
  group,
  focus,
  onOpen,
}: {
  v: Versus;
  colors: Colors;
  scale: readonly GradeStep[];
  group: Group;
  focus: string | null;
  onOpen: (at: OpenAt) => void;
}) {
  // The answers and code's checks, from the sessions' own turns (the session page's key).
  const ids = sessionsOf(group);
  const turns = useQueries({ queries: ids.map((id) => ({ queryKey: ["bench", "turns", id], queryFn: () => benchApi.turns(id) })) });
  const turnOf = (c: Cell): Turn | null => (turns[ids.indexOf(c.session_id)]?.data as Turns | undefined)?.turns.find((t) => t.id === c.answer_id) ?? null;
  const loading = turns.some((t) => t.isPending);
  const questions = focus ? [...group.questions].sort((x, y) => Number(y.key === focus) - Number(x.key === focus)) : group.questions;
  return (
    <div className="space-y-3 px-4 pb-6">
      <SheetHeader className="px-0">
        <SheetTitle lang="fr">{group.name}</SheetTitle>
        <SheetDescription className="flex flex-wrap gap-x-4 gap-y-1 text-xs tabular-nums">
          {SIDE_KEYS.map((k) => (
            <span key={k} className="flex items-center gap-1.5">
              <SideName v={v} side={k} colors={colors} /> {tallyLine(group[k])}
            </span>
          ))}
          <span className="font-medium">{W.against(groupDiff(group))}</span>
        </SheetDescription>
      </SheetHeader>
      {loading && <Skeleton className="h-24" />}
      <ol className="space-y-3">
        {questions.map((q) => (
          <li key={q.key} className={cn("space-y-2 rounded-lg border p-2", q.key === focus && "ring-1 ring-ring/40")}>
            <p className="flex flex-wrap items-baseline gap-x-2 text-xs">
              <span className="font-mono font-medium">{q.label}</span>
              {q.change && <Verdicts q={q} colors={colors} />}
              <span lang="fr" className="min-w-0 flex-1 text-muted-foreground">
                {q.text}
              </span>
            </p>
            <div className="grid gap-3 md:grid-cols-2">
              {SIDE_KEYS.map((k) => {
                const cell = q[k];
                return (
                  <SideAnswer
                    key={k}
                    head={<SideName v={v} side={k} colors={colors} />}
                    cell={cell}
                    turn={cell ? turnOf(cell) : null}
                    scale={scale}
                    read={!cell || turns[ids.indexOf(cell.session_id)]?.data !== undefined}
                    onOpen={(c) => onOpen({ setId: c.set_id, session: c.session_id, question: c.question_id })}
                  />
                );
              })}
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}

const SHORT = 280;

/** The PO's grade, its face and its value, its word in the title; nothing when not graded. */
export function GradeMark({ grade, scale }: { grade: number | null | undefined; scale: readonly GradeStep[] }) {
  if (grade === null || grade === undefined) return null;
  const step = scale.find((g) => g.value === grade);
  return (
    <ActionHint hint={step ? `${W.grade}: ${step.label}` : W.grade}>
      <span
        className="inline-flex items-center gap-0.5 font-mono tabular-nums"
        aria-label={`${W.grade} ${grade}`}
      >
        <GradeIcon value={grade} toned className="size-3" /> {grade}
      </span>
    </ActionHint>
  );
}

export function SideAnswer({
  head,
  cell,
  turn,
  scale,
  read,
  onOpen,
}: {
  head: ReactNode;
  cell: Cell | null;
  turn: Turn | null;
  scale: readonly GradeStep[];
  read: boolean; // its session's turns are loaded: a missing answer then moved since
  onOpen: (c: Cell) => void;
}) {
  const { AnswerTrace } = useTarget();
  const [whole, setWhole] = useState(false);
  if (!cell) {
    return (
      <div className="min-w-0 space-y-1 text-xs">
        <p className="flex items-center gap-2">{head}</p>
        <p className="text-muted-foreground">{W.notAsked}</p>
      </div>
    );
  }
  const text = turn?.answer ?? null;
  const verdict = cell.verdict ?? (cell.not_answered ? W.notAnswered(cell.not_answered) : W.notJudged);
  const comment = cell.comment ?? turn?.comment ?? null;
  return (
    <div className="min-w-0 space-y-1 text-xs">
      <p className="flex flex-wrap items-center gap-x-2">
        {head}
        <span className={cn("font-medium", cell.verdict ? VERDICT_TONE[cell.verdict] : "text-muted-foreground")}>{verdict}</span>
        <GradeMark grade={cell.grade ?? turn?.grade} scale={scale} />
        <ActionHint hint={W.openInBench}>
          <Button size="xs" variant="ghost" className="ml-auto h-auto px-1" onClick={() => onOpen(cell)}>
            #{cell.session_id} {cell.question_id} <ExternalLink aria-hidden />
          </Button>
        </ActionHint>
      </p>
      {comment && (
        <p lang="fr" className="text-muted-foreground italic">
          {comment}
        </p>
      )}
      {cell.reasons.length > 0 && (
        <ul className="list-inside list-disc text-muted-foreground">
          {cell.reasons.map((r, i) => (
            <li key={i}>{r}</li>
          ))}
        </ul>
      )}
      {text !== null && (
        <div className="rounded-md border bg-muted/20 px-2 py-1.5">
          <p lang="fr" className="whitespace-pre-wrap">
            {whole || text.length <= SHORT ? text : `${text.slice(0, SHORT)}…`}
          </p>
          {text.length > SHORT && (
            <Button size="xs" variant="link" className="h-auto p-0" onClick={() => setWhole(!whole)}>
              {whole ? W.less : W.whole}
            </Button>
          )}
        </div>
      )}
      {turn ? (
        <AnswerTrace answerId={turn.id} score={turn.score} defaultOpen className="pl-0" />
      ) : (
        read && <p className="text-muted-foreground">{W.moved}</p>
      )}
    </div>
  );
}
