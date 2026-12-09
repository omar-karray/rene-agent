"use client";

import { skipToken, useQueries, useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { Fragment, useState, type ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, LabelList, Tooltip, XAxis, YAxis, type TooltipContentProps } from "recharts";
import type { NameType, ValueType } from "recharts/types/component/DefaultTooltipContent";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import type { ModelColor, OpenAt } from "@/lib/bench-results";
import { REFUSAL_CHECKS, REFUSAL_LABELS } from "@/lib/bench-trace";
import {
  SIDE_KEYS,
  changedIn,
  chartRows,
  diffLine,
  groupDiff,
  parseSide,
  rate,
  routesLine,
  sessionsOf,
  sideColors,
  sideVerdicts,
  tallyLine,
  toolCell,
  toolRows,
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
import { QueryError } from "../_components/status";
import { benchApi, type AnswerScore, type BenchAnswer, type SessionDetail, type SessionScore } from "./bench-api";
import { AnswerTrace } from "./bench-trace";
import { SidePicker } from "./session-picker";

/*
 * « Results », the comparison (TC.34 part 8; owner: « pro, a pleasure to compare the two and see everything… do not
 * overcomplicate »). Three blocks, then the side panel:
 *
 * 1. **What to compare**: model against model over the selection at the top of Results (one selection drives the whole
 *    tab, no picker here); or two runs, two sides, each a session of any set or one deck of it (`138:a`), so two
 *    sessions (before and after a prompt, the router on or off), or one session's two decks.
 * 2. **One line**: each side's pass, partial, fail, and the difference (« +5 pass, −3 fail »).
 * 3. **One chart**: per area (per layer within one set), two thin bars, each side's pass rate, in the two models'
 *    tokens (`--model-1`, `--model-2`, by provider as everywhere in Results), one axis, a recessive grid, the rate at
 *    each bar's end in text ink; its table view lists the same numbers. Hover: the area, each side's tally, the
 *    difference, the questions whose verdicts differ. A click on a bar or a row opens the side panel.
 * 4. **What changed, with the tools**: the questions whose verdicts differ (drops first), each a neutral chip « q02 ·
 *    A partial / B pass » opening the side panel on it (two sides, not a before and an after: no arrow); per side,
 *    each tool and how it ran, the intent's routes, and what code refused on the way.
 * 5. **The side panel**, to debug: each question of the area, the two sides side by side: the verdict and its reasons,
 *    the answer (short, unfolds), the trace (the workbench's own, `bench-trace.tsx`, unfolded: each tool call with its
 *    arguments and outcome, code's refusals, the fallback); one click opens the answer in the bench.
 *
 * Text wears text inks, never a series colour; verdicts keep the signal colours on their word only, never on the chip
 * or row that holds them.
 */

const COLOR: Record<ModelColor, string> = { "model-1": "var(--model-1)", "model-2": "var(--model-2)", "model-other": "var(--model-other)" };
const AXIS_TICK = { className: "fill-muted-foreground font-mono text-xs" };
const ROW_PX = 34;
const TH = "py-1 pr-3 text-left font-normal text-muted-foreground";
const TD = "py-1 pr-3 font-mono tabular-nums";
const VERDICT_TONE: Record<string, string> = { pass: "text-ok", partial: "text-warn", fail: "text-bad" };

type Sides = { a: string; b: string } | null;

/** `given`: the selection at the top of Results (null: the latest golden pass), what model against model reads. */
export function VersusSection({ given, onOpen }: { given: number[] | null; onOpen: (at: OpenAt) => void }) {
  const [mode, setMode] = useState<VersusMode>("models");
  const [sides, setSides] = useState<Sides>(null);
  const args = versusArgs(mode, given, sides);
  const versus = useQuery({
    queryKey: ["bench", "versus", args],
    queryFn: args ? () => benchApi.versus(args) : skipToken, // two runs, not compared yet: nothing to ask
    placeholderData: (previous) => previous,
  });
  const [panel, setPanel] = useState<{ group: string; focus: string | null } | null>(null);
  const v = args ? versus.data : undefined; // never the other mode's answer, kept as placeholder
  const open = (group: string, focus: string | null = null) => setPanel({ group, focus });
  const colors = v ? sideColors(v.sides) : null;
  return (
    <section aria-label="Comparison" className="space-y-3 rounded-xl border bg-background px-4 py-3">
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 className="text-sm font-medium">Comparison</h2>
        <p className="min-w-0 flex-1 text-xs text-muted-foreground">
          Two sides, question by question. Model against model reads the selection above; two runs sets one session or
          deck against another (before and after a prompt, the router on or off). Click a bar or a row for each answer,
          its tool calls and what code refused.
        </p>
      </header>
      <Picker mode={mode} onMode={setMode} sides={sides} onSides={setSides} />
      {args && versus.error && <QueryError error={versus.error} />}
      {args && !v && versus.isPending && <Skeleton className="h-48" />}
      {!args && <p className="text-xs text-muted-foreground">Pick side A and side B, then Compare.</p>}
      {v && colors && (
        <>
          <SummaryLine v={v} colors={colors} />
          {v.groups.length === 0 ? (
            <p className="text-xs text-muted-foreground">Nothing answered on either side yet.</p>
          ) : (
            <ChartOrTable v={v} colors={colors} onGroup={(g) => open(g)} />
          )}
          <Changed colors={colors} v={v} onPick={(q) => open(q.group, q.key)} />
          <Tools v={v} colors={colors} />
          <DebugPanel v={v} colors={colors} panel={panel} onClose={() => setPanel(null)} onOpen={onOpen} />
        </>
      )}
    </section>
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
  const [a, setA] = useState(sides?.a ?? "");
  const [b, setB] = useState(sides?.b ?? "");
  const pa = parseSide(a);
  const pb = parseSide(b);
  const refused = (a.trim() !== "" && pa === null) || (b.trim() !== "" && pb === null);
  // Each side: typed, or picked (set, session, chat), the picker writing the same string into the field.
  const field = (id: string, value: string, set: (s: string) => void, side: "A" | "B") => (
    <span className="flex items-center gap-1.5">
      <label className="flex items-center gap-1.5" htmlFor={id}>
        <span className="text-muted-foreground">side {side}</span>
        <Input id={id} className="h-7 w-28 font-mono text-xs" placeholder="138:a" value={value} onChange={(e) => set(e.target.value)} />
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
      {tab("models", "Model against model")}
      {tab("runs", "Two runs")}
      {mode === "runs" && (
        <>
          <form
            className="flex flex-wrap items-center gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (pa && pb) onSides({ a: pa, b: pb });
            }}
          >
            {field("versus-a", a, setA, "A")}
            {field("versus-b", b, setB, "B")}
            <Button size="sm" variant="outline" type="submit" disabled={!pa || !pb}>
              Compare
            </Button>
          </form>
          <span className={cn("text-muted-foreground", refused && "text-bad")}>
            a session id, any set; « :a » or « :b » for one deck (138:a against 138:b: one session&apos;s two decks)
          </span>
        </>
      )}
    </div>
  );
}

// ── 2. The line ────────────────────────────────────────────────────────────────────────────────────────────────

function Swatch({ color }: { color: ModelColor }) {
  return <span aria-hidden className="inline-block size-2.5 shrink-0 rounded-sm" style={{ background: COLOR[color] }} />;
}

function SideName({ v, side, colors }: { v: Versus; side: SideKey; colors: Record<SideKey, ModelColor> }) {
  const s = v.sides.find((x) => x.key === side);
  return (
    <span className="inline-flex min-w-0 items-center gap-1.5">
      <Swatch color={colors[side]} />
      <span className="truncate font-mono" title={s?.models.join(", ")}>
        {s?.label ?? side.toUpperCase()}
      </span>
    </span>
  );
}

/** A question's two verdicts, « A partial / B pass »: each side's dot and letter, each verdict word in its signal
 * colour; the container stays neutral. Two models are not a before and an after: never an arrow. */
function Verdicts({ q, colors }: { q: VersusQuestion; colors: Record<SideKey, ModelColor> }) {
  return (
    <span className="inline-flex items-center gap-1 font-mono" title={verdictsLine(q)}>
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
  );
}

function SummaryLine({ v, colors }: { v: Versus; colors: Record<SideKey, ModelColor> }) {
  return (
    <div className="space-y-0.5 text-xs">
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 tabular-nums" aria-label="Each side's verdicts and the difference">
        {SIDE_KEYS.map((k) => (
          <span key={k} className="flex items-center gap-1.5">
            <span className="text-muted-foreground">{k.toUpperCase()}</span>
            <SideName v={v} side={k} colors={colors} />
            <span>{tallyLine(v.totals[k])}</span>
            <span className="text-muted-foreground">({rate(v.totals[k])})</span>
          </span>
        ))}
        <span className="font-medium">B against A: {diffLine(v.diff)}</span>
      </p>
      <p className="text-muted-foreground">
        {v.line} · per {v.group_by} · every number counted by code from the stored answers
      </p>
    </div>
  );
}

// ── 3. The chart, or its table ─────────────────────────────────────────────────────────────────────────────────

function ChartOrTable({ v, colors, onGroup }: { v: Versus; colors: Record<SideKey, ModelColor>; onGroup: (group: string) => void }) {
  const [view, setView] = useState<"chart" | "table">("chart");
  return (
    <figure className="space-y-2">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
        <ul className="flex flex-wrap gap-x-4 gap-y-1" aria-label="Sides">
          {SIDE_KEYS.map((k) => (
            <li key={k}>
              <SideName v={v} side={k} colors={colors} />
            </li>
          ))}
        </ul>
        <span className="flex-1 text-muted-foreground">pass rate per {v.group_by}, over the answers code judged</span>
        <div role="group" aria-label="Comparison: view" className="flex gap-1">
          {(["chart", "table"] as const).map((x) => (
            <Button key={x} size="xs" variant="ghost" aria-pressed={view === x} className={cn(view === x && "bg-muted")} onClick={() => setView(x)}>
              {x}
            </Button>
          ))}
        </div>
      </div>
      {view === "chart" ? <VersusChart v={v} colors={colors} onGroup={onGroup} /> : <VersusTable v={v} onGroup={onGroup} />}
    </figure>
  );
}

function VersusChart({ v, colors, onGroup }: { v: Versus; colors: Record<SideKey, ModelColor>; onGroup: (group: string) => void }) {
  const rows = chartRows(v);
  const pick = (entry: unknown) => onGroup((entry as { payload: ChartRow }).payload.name);
  return (
    <div role="img" aria-label={`Pass rate per ${v.group_by}, side A against side B, ${rows.length} rows; the table view lists them`}>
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
      <p className="font-medium">B against A: {groupDiff(row.group)}</p>
      {changed.length > 0 ? (
        <p className="font-mono">
          <span className="font-sans text-muted-foreground">verdicts differ: </span>
          {changed.slice(0, 8).map((q, i) => (
            <Fragment key={q.key}>
              {i > 0 && " · "}
              {q.label} <Verdicts q={q} colors={colors} />
            </Fragment>
          ))}
          {changed.length > 8 && ` · and ${changed.length - 8} more`}
        </p>
      ) : (
        <p className="text-muted-foreground">no verdict changed</p>
      )}
      <p className="text-muted-foreground">click for each answer and its tool calls</p>
    </div>
  );
}

function VersusTable({ v, onGroup }: { v: Versus; onGroup: (group: string) => void }) {
  return (
    <div className="max-h-[60dvh] overflow-auto">
      <table className="w-full text-xs">
        <thead>
          <tr>
            {[v.group_by === "area" ? "Area" : "Layer", "A", "A rate", "B", "B rate", "B against A", "Changed"].map((h) => (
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

// ── 4. What changed, with the tools ────────────────────────────────────────────────────────────────────────────

function Changed({ v, colors, onPick }: { v: Versus; colors: Record<SideKey, ModelColor>; onPick: (q: VersusQuestion) => void }) {
  return (
    <div className="space-y-1 border-t pt-2 text-xs">
      <h3 className="font-medium">What changed</h3>
      {v.changed.length === 0 ? (
        <p className="text-muted-foreground">No question has a different verdict on the two sides.</p>
      ) : (
        <ul className="flex flex-wrap gap-1.5" aria-label="Questions whose verdicts differ between the sides">
          {v.changed.map((q) => (
            <li key={q.key}>
              <Button size="xs" variant="outline" className="font-mono" onClick={() => onPick(q)} title={q.text}>
                {q.label}
                <span className="text-muted-foreground">·</span>
                <Verdicts q={q} colors={colors} />
                <span lang="fr" className="font-sans text-muted-foreground">
                  {q.group}
                </span>
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Tools({ v, colors }: { v: Versus; colors: Record<SideKey, ModelColor> }) {
  const rows = toolRows(v);
  return (
    <div className="space-y-2 border-t pt-2 text-xs">
      <h3 className="font-medium">Tools and code&apos;s gates</h3>
      {rows.length > 0 ? (
        <div className="max-h-80 overflow-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className={TH}>Tool</th>
                {SIDE_KEYS.map((k) => (
                  <th key={k} className={TH}>
                    <SideName v={v} side={k} colors={colors} />
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.name} className="border-t">
                  <td className="py-1 pr-3 font-mono">{r.name}</td>
                  {SIDE_KEYS.map((k) => (
                    <td key={k} className={cn(TD, r[k]?.refused && "text-bad")}>
                      {toolCell(r[k])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-muted-foreground">No tool call on either side.</p>
      )}
      <dl className="grid gap-x-4 gap-y-1 sm:grid-cols-[max-content_1fr_1fr]">
        <dt className="text-muted-foreground" />
        {SIDE_KEYS.map((k) => (
          <dd key={k} className="font-medium">
            <SideName v={v} side={k} colors={colors} />
          </dd>
        ))}
        <GateLine label="routes the intent took" v={v} cell={(t) => routesLine(t.routes)} />
        <GateLine label="intent fell back to the agent" v={v} cell={(t) => String(t.intent_fallbacks)} />
        <GateLine
          label="answers refused per check"
          v={v}
          cell={(t) =>
            REFUSAL_CHECKS.map((c) => [c, t.gates.refusals?.find((r) => r.check === c)?.answers ?? 0] as const)
              .filter(([, n]) => n > 0)
              .map(([c, n]) => `${REFUSAL_LABELS[c]} ${n}`)
              .join(" · ") || "none"
          }
        />
        <GateLine label="calls refused by code" v={v} cell={(t) => String(t.gates.refused_calls ?? 0)} />
        <GateLine
          label="retries passed · fallbacks · steered"
          v={v}
          cell={(t) => `${t.gates.retried ?? 0} · ${t.gates.fallbacks ?? 0} · ${t.gates.steered ?? 0}`}
        />
      </dl>
    </div>
  );
}

function GateLine({ label, v, cell }: { label: string; v: Versus; cell: (t: Versus["tools"][SideKey]) => string }) {
  return (
    <>
      <dt className="text-muted-foreground">{label}</dt>
      {SIDE_KEYS.map((k) => (
        <dd key={k} className="font-mono tabular-nums">
          {v.tools[k] ? cell(v.tools[k]) : "—"}
        </dd>
      ))}
    </>
  );
}

// ── 5. The side panel: each answer, its trace ──────────────────────────────────────────────────────────────────

function DebugPanel({
  v,
  colors,
  panel,
  onClose,
  onOpen,
}: {
  v: Versus;
  colors: Record<SideKey, ModelColor>;
  panel: { group: string; focus: string | null } | null;
  onClose: () => void;
  onOpen: (at: OpenAt) => void;
}) {
  const group = panel ? (v.groups.find((g) => g.name === panel.group) ?? null) : null;
  return (
    <Sheet open={group !== null} onOpenChange={(o) => !o && onClose()}>
      <SheetContent side="right" className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-5xl">
        {group && <PanelBody v={v} colors={colors} group={group} focus={panel?.focus ?? null} onOpen={onOpen} />}
      </SheetContent>
    </Sheet>
  );
}

function PanelBody({
  v,
  colors,
  group,
  focus,
  onOpen,
}: {
  v: Versus;
  colors: Record<SideKey, ModelColor>;
  group: Group;
  focus: string | null;
  onOpen: (at: OpenAt) => void;
}) {
  // The answers and their traces, from the sessions' own reads (the workbench's), and code's checks from their scores.
  const ids = sessionsOf(group);
  const details = useQueries({ queries: ids.map((id) => ({ queryKey: ["bench", "session", id], queryFn: () => benchApi.session(id) })) });
  const scores = useQueries({ queries: ids.map((id) => ({ queryKey: ["bench", "score", id, "versus"], queryFn: () => benchApi.score(id) })) });
  const answerOf = (c: Cell): BenchAnswer | null => {
    const d = details[ids.indexOf(c.session_id)]?.data as SessionDetail | undefined;
    const latest = d?.questions.find((q) => q.id === c.question_id)?.chats[c.slot].latest ?? null;
    return latest?.id === c.answer_id ? latest : null;
  };
  const scoreOf = (c: Cell): AnswerScore | undefined =>
    (scores[ids.indexOf(c.session_id)]?.data as SessionScore | undefined)?.answers.find((s) => s.answer_id === c.answer_id);
  const loading = details.some((d) => d.isPending);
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
          <span className="font-medium">B against A: {groupDiff(group)}</span>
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
              {SIDE_KEYS.map((k) => (
                <SideAnswer
                  key={k}
                  head={<SideName v={v} side={k} colors={colors} />}
                  cell={q[k]}
                  answer={q[k] ? answerOf(q[k] as Cell) : null}
                  score={q[k] ? scoreOf(q[k] as Cell) : undefined}
                  read={!q[k] || details[ids.indexOf((q[k] as Cell).session_id)]?.data !== undefined}
                  onOpen={(c) => onOpen({ setId: c.set_id, session: c.session_id, question: c.question_id })}
                />
              ))}
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}

const SHORT = 280;

function SideAnswer({
  head,
  cell,
  answer,
  score,
  read,
  onOpen,
}: {
  head: ReactNode;
  cell: Cell | null;
  answer: BenchAnswer | null;
  score: AnswerScore | undefined;
  read: boolean; // its session's answers are loaded: a missing answer then moved since
  onOpen: (c: Cell) => void;
}) {
  const [whole, setWhole] = useState(false);
  if (!cell) {
    return (
      <div className="min-w-0 space-y-1 text-xs">
        <p className="flex items-center gap-2">{head}</p>
        <p className="text-muted-foreground">Not asked on this side.</p>
      </div>
    );
  }
  const text = answer?.answer ?? null;
  const verdict = cell.verdict ?? (cell.not_answered ? `not answered · ${cell.not_answered}` : "not judged");
  return (
    <div className="min-w-0 space-y-1 text-xs">
      <p className="flex flex-wrap items-center gap-x-2">
        {head}
        <span className={cn("font-medium", cell.verdict ? VERDICT_TONE[cell.verdict] : "text-muted-foreground")}>{verdict}</span>
        <Button size="xs" variant="ghost" className="ml-auto h-auto px-1" onClick={() => onOpen(cell)} title="Open this answer in the bench">
          #{cell.session_id} {cell.question_id} <ExternalLink aria-hidden />
        </Button>
      </p>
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
              {whole ? "less" : "the whole answer"}
            </Button>
          )}
        </div>
      )}
      {answer ? (
        <AnswerTrace answer={answer} score={score} defaultOpen className="pl-0" />
      ) : (
        read && <p className="text-muted-foreground">The answer moved since (asked again): open it in the bench.</p>
      )}
    </div>
  );
}
