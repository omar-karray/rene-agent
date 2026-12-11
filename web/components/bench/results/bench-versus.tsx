"use client";

import { skipToken, useQueries, useQuery } from "@tanstack/react-query";
import { ExternalLink, ListChecks, X } from "lucide-react";
import { Fragment, useState, type ReactNode } from "react";
import { QueryError } from "@/app/console/_components/status";
import { ChartLegend, ChartTable, ChartTableFrame, ChartTooltip, ViewToggle, type ChartView } from "@/components/kit/console/chart/chart-parts";
import { ColumnChart, type Category } from "@/components/kit/console/chart/column-chart";
import { StackedColumns } from "@/components/kit/console/chart/stacked-columns";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { gradeParts, type GradeStep, type OpenAt } from "@/lib/bench-results";
import type { PickedSession } from "@/lib/bench-pickers";
import {
  againstA,
  againstBase,
  answeredKeys,
  askedKeys,
  changedIn,
  chartRows,
  colorsOf,
  filled,
  rate,
  rekey,
  removeFromSlots,
  sessionsOf,
  sideVerdicts,
  slotColors,
  tableRows,
  tallyLine,
  verdictsLine,
  versusArgs,
  type Cell,
  type Group,
  type SideColor,
  type SideKey,
  type Sided,
  type Slots,
  type Versus,
  type VersusMode,
  type VersusQuestion,
} from "@/lib/bench-versus";
import { cn } from "@/lib/utils";
import { benchApi, type Turn, type Turns } from "../api";
import { BENCH } from "../dictionary";
import { GradeIcon, GradeLine } from "../grading/grade-icon";
import { useTarget } from "../target";
import { COLOR, Swatch, VERDICT_KINDS, VERDICT_TONE } from "./chart-kit";
import { resultsApi } from "./client";
import { SessionsModal } from "./sessions-modal";
import type { ResultsParts } from "./target-parts";
import { ActionHint } from "../action-hint";

/*
 * « Results », the comparison (TC.34 part 8; owner: « pro, a pleasure to compare the two and see everything… do not
 * overcomplicate »; round 10: the charts, and « up to 4 sessions in comparison »; FigCraft « Results / Comparison
 * block »):
 *
 * 1. **What to compare**: model against model over the selection at the top of Results (one selection drives the whole
 *    tab, no picker here); or two to four sessions, each of any set, picked in the « Pick sessions » modal. A session
 *    sits in a slot, A (the baseline) to D, and keeps its letter and colour when another is removed.
 * 2. **One line**: each side's pass, partial, fail, the PO's grades, and each side against the baseline.
 * 3. **The charts, or their table**: the verdict mix, one stacked column per side (status colours, each part named
 *    beside it); per area (per layer within one set), grouped columns of each side's pass rate, turning to bars when
 *    the names have no room; an en dash where a side has no answer. Hover: the area, each side's tally, each side
 *    against the baseline, the questions whose verdicts differ. A click on a column or a row opens the side panel.
 * 4. **What moved, with the target's figures**: the questions whose verdicts differ (drops against the baseline
 *    first), each a neutral chip « q02 · A partial / B pass »; per side, what the system under test reports.
 * 5. **The side panel**, to debug: each question of the area, the sides side by side: code's verdict and its reasons,
 *    the PO's grade beside it (never merged), the answer, the trace; one click opens the answer in its session.
 *
 * Text wears text inks, never a series colour; verdicts keep the status colours on their word and their marks only.
 * Three and four sessions wait for the API's next route (`compare?sides=`): until then the block says so.
 */

const W = BENCH.results.versus;

type Colors = Sided<SideColor>;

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
  sides?: { a: number; b: number } | null;
  scale: readonly GradeStep[];
  parts?: ResultsParts;
  onOpen: (at: OpenAt) => void;
}) {
  const [mode, setMode] = useState<VersusMode>(initial ? "runs" : "models");
  const [slots, setSlots] = useState<Slots>(initial ? { a: initial.a, b: initial.b } : {});
  const [known, setKnown] = useState<Map<number, PickedSession>>(new Map());
  const [picking, setPicking] = useState(false);
  const asked = versusArgs(mode, given, slots);
  const versus = useQuery({
    queryKey: ["bench", "versus", asked],
    queryFn: asked ? () => resultsApi.compare(asked) : skipToken,
    placeholderData: (previous) => previous,
    // the answer's packed a, b, c, d back to the slots picked (A, C, D when B was removed)
    select: (v: Versus) => (asked && "keys" in asked ? rekey(v, asked.keys) : v),
  });
  const [panel, setPanel] = useState<{ group: string; focus: string | null } | null>(null);
  const v = asked ? versus.data : undefined; // never the other mode's answer, kept as placeholder
  return (
    <section aria-label={W.title} className="space-y-3 rounded-xl border bg-background px-4 py-3">
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 className="text-sm font-medium">{W.title}</h2>
        <p className="min-w-0 flex-1 text-xs text-muted-foreground">{W.hint}</p>
      </header>
      <Picker mode={mode} onMode={setMode} slots={slots} known={known} onRemove={(k) => setSlots(removeFromSlots(slots, k))} onPick={() => setPicking(true)} />
      {asked && versus.error && <QueryError error={versus.error} />}
      {asked && !v && versus.isPending && <Skeleton className="h-48" />}
      {mode === "runs" && !asked && <p className="text-xs text-muted-foreground">{W.pickSides}</p>}
      {v && (
        <div className={cn("space-y-3 transition-opacity", versus.isPlaceholderData && "opacity-60")}>
          <Compared v={v} scale={scale} parts={parts} panel={panel} onPanel={(group, focus = null) => setPanel({ group, focus })} onClose={() => setPanel(null)} onOpen={onOpen} />
        </div>
      )}
      <SessionsModal
        open={picking}
        onOpenChange={setPicking}
        kind="compare"
        slots={slots}
        known={known}
        onCompare={(next, names) => {
          setSlots(next);
          setKnown(names);
          setMode("runs");
        }}
      />
    </section>
  );
}

/** What compared sides show: the line, the charts, what moved, the target's figures, the side panel. */
export function Compared({
  v,
  scale,
  parts,
  panel,
  onPanel,
  onClose,
  onOpen,
}: {
  v: Versus;
  scale: readonly GradeStep[];
  parts: ResultsParts;
  panel: { group: string; focus: string | null } | null;
  onPanel: (group: string, focus?: string | null) => void;
  onClose: () => void;
  onOpen: (at: OpenAt) => void;
}) {
  const { VersusTools } = parts;
  const keys = answeredKeys(v);
  const colors = colorsOf(v);
  return (
    <>
      <SummaryLine v={v} keys={keys} colors={colors} scale={scale} />
      {keys.length < 2 && <p className="text-xs text-muted-foreground">{W.oneSide}</p>}
      {v.groups.length === 0 ? <p className="text-xs text-muted-foreground">{W.nothing}</p> : <ChartsOrTable v={v} keys={keys} colors={colors} onGroup={(g) => onPanel(g)} />}
      {keys.length >= 2 && <Changed v={v} keys={keys} colors={colors} onPick={(q) => onPanel(q.group, q.key)} />}
      {VersusTools ? (
        <VersusTools versus={v} keys={keys} sideName={(k) => <SideName v={v} side={k} colors={colors} />} />
      ) : (
        <SideFigures v={v} keys={keys} colors={colors} />
      )}
      <DebugPanel v={v} keys={keys} colors={colors} scale={scale} panel={panel} onClose={onClose} onOpen={onOpen} />
    </>
  );
}

// ── 1. What to compare ─────────────────────────────────────────────────────────────────────────────────────────

/** The mode tabs and, comparing sessions, one chip per filled slot (A–D), each with its ×. */
export function Picker({
  mode,
  onMode,
  slots,
  known,
  onRemove,
  onPick,
}: {
  mode: VersusMode;
  onMode: (next: VersusMode) => void;
  slots: Slots;
  known: ReadonlyMap<number, PickedSession>;
  onRemove: (key: SideKey) => void;
  onPick: () => void;
}) {
  const keys = filled(slots);
  const colors = slotColors(keys);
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
          {keys.length > 0 && (
            <ul className="flex flex-wrap items-center gap-1.5" aria-label={W.sides}>
              {keys.map((k) => {
                const id = slots[k] as number;
                const name = known.get(id)?.name;
                return (
                  <li key={k} className="inline-flex max-w-full items-center gap-1 rounded-md border py-0.5 pr-0.5 pl-1.5">
                    <Swatch color={colors[k] ?? "slot-a"} />
                    <span className="font-medium">{k.toUpperCase()}</span>
                    <span className="font-mono">#{id}</span>
                    {name && !name.startsWith("#") && <span className="max-w-40 truncate text-muted-foreground">{name}</span>}
                    <Button size="icon-xs" variant="ghost" aria-label={BENCH.results.picker.remove(id)} onClick={() => onRemove(k)}>
                      <X aria-hidden />
                    </Button>
                  </li>
                );
              })}
            </ul>
          )}
          <Button size="sm" variant="outline" onClick={onPick}>
            <ListChecks aria-hidden /> {keys.length ? W.change : BENCH.results.picker.pick}
          </Button>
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
      <Swatch color={colors[side] ?? "model-other"} />
      <span className="truncate font-mono" title={title}>
        {s?.label ?? side.toUpperCase()}
      </span>
    </span>
  );
}

/** A question's verdicts, « A partial / B pass »: each side's mark and letter, each verdict word in its status
 * colour; the container stays neutral. Sides are not a before and an after: never an arrow. */
function Verdicts({ q, keys, colors }: { q: VersusQuestion; keys: readonly SideKey[]; colors: Colors }) {
  return (
    <ActionHint hint={verdictsLine(q, askedKeys(q, keys))}>
      <span className="inline-flex items-center gap-1 font-mono">
        {sideVerdicts(q, askedKeys(q, keys)).map(({ side, verdict }, i) => (
          <Fragment key={side}>
            {i > 0 && <span className="text-muted-foreground">/</span>}
            <span className="inline-flex items-center gap-1">
              <Swatch color={colors[side] ?? "model-other"} />
              {side.toUpperCase()}
              <span className={verdict ? VERDICT_TONE[verdict] : "text-muted-foreground"}>{verdict ?? "—"}</span>
            </span>
          </Fragment>
        ))}
      </span>
    </ActionHint>
  );
}

function SummaryLine({ v, keys, colors, scale }: { v: Versus; keys: readonly SideKey[]; colors: Colors; scale: readonly GradeStep[] }) {
  const base = keys[0]?.toUpperCase() ?? "A";
  return (
    <div className="space-y-0.5 text-xs">
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 tabular-nums" aria-label={W.line}>
        {keys.map((k) => {
          const t = v.totals[k];
          return (
            <span key={k} className="flex items-center gap-1.5">
              <span className="text-muted-foreground">{k.toUpperCase()}</span>
              <SideName v={v} side={k} colors={colors} />
              {t && <span>{tallyLine(t)}</span>}
              <span className="text-muted-foreground">({rate(t)})</span>
            </span>
          );
        })}
        {/* the API's own counts (diffs), the sides drawn only */}
        {againstA(v)
          .filter(({ side }) => keys.includes(side))
          .map(({ side, line }) => (
            <span key={side} className="font-medium">
              {W.againstBase(side.toUpperCase(), base, line)}
            </span>
          ))}
      </p>
      <p className="flex flex-wrap gap-x-4 gap-y-1 tabular-nums" aria-label={W.grades}>
        {keys.map((k) => (
          <span key={k} className="flex items-center gap-1.5">
            <span className="text-muted-foreground">{k.toUpperCase()}</span>
            <GradeLine parts={gradeParts(v.totals[k]?.grades, scale)} none={BENCH.common.notGraded} />
          </span>
        ))}
      </p>
      <p className="text-muted-foreground">{W.source(v.line, v.group_by)}</p>
    </div>
  );
}

// ── 3. The charts, or their table ──────────────────────────────────────────────────────────────────────────────

function ChartsOrTable({ v, keys, colors, onGroup }: { v: Versus; keys: readonly SideKey[]; colors: Colors; onGroup: (group: string) => void }) {
  const [view, setView] = useState<ChartView>("chart");
  return (
    <figure className="space-y-2">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        {/* one series needs no legend: the name under its column says it */}
        {keys.length > 1 ? (
          <ChartLegend
            label={W.sides}
            className="flex-1"
            items={keys.map((k) => ({ key: k, label: `${k.toUpperCase()} ${v.sides.find((s) => s.key === k)?.label ?? ""}`, color: COLOR[colors[k] ?? "model-other"] }))}
          />
        ) : (
          <span className="flex-1" />
        )}
        <ViewToggle title={W.title} view={view} onView={setView} />
      </div>
      {view === "chart" ? (
        <div className="flex flex-wrap items-start gap-6">
          <VerdictMix v={v} keys={keys} colors={colors} />
          <div className="min-w-[18rem] flex-1">
            <PerGroup v={v} keys={keys} colors={colors} onGroup={onGroup} />
          </div>
        </div>
      ) : (
        <VersusTable v={v} keys={keys} onGroup={onGroup} />
      )}
    </figure>
  );
}

/** Each side's verdicts over the comparison: one stacked column per side (FigCraft « Results / Verdict mix »). */
export function VerdictMix({ v, keys, colors }: { v: Versus; keys: readonly SideKey[]; colors: Colors }) {
  const label = (s: SideKey) => v.sides.find((x) => x.key === s)?.label ?? s.toUpperCase();
  return (
    <div className="space-y-1">
      <p className="text-xs font-medium">{W.mix}</p>
      <StackedColumns
        label={W.mixChart(keys.length)}
        kinds={VERDICT_KINDS}
        partLabel={(kind, n) => W.mixPart(kind, n)}
        wholes={keys.map((k) => {
          const t = v.totals[k];
          return {
            key: k,
            name: `${k.toUpperCase()} ${label(k)}`,
            color: COLOR[colors[k] ?? "model-other"],
            sub: BENCH.results.judged(t?.judged ?? 0),
            values: { pass: t?.passed ?? 0, partial: t?.partial ?? 0, fail: t?.failed ?? 0 },
          };
        })}
        tooltip={(w) => {
          const t = v.totals[w.key as SideKey];
          return (
            <ChartTooltip
              title={w.name}
              rows={[
                ...VERDICT_KINDS.map((k) => ({ key: k.key, color: k.color, value: String(w.values[k.key] ?? 0), label: k.key })),
                ...(t?.not_answered ? [{ key: "na", value: String(t.not_answered), label: W.notAnsweredOut(t.not_answered).replace(/^\d+ /, "") }] : []),
              ]}
              footer={W.rateOfSide(rate(t))}
            />
          );
        }}
      />
    </div>
  );
}

/** Each side's pass rate per area (per layer within one set): grouped columns, bars when the names have no room. */
function PerGroup({ v, keys, colors, onGroup }: { v: Versus; keys: readonly SideKey[]; colors: Colors; onGroup: (group: string) => void }) {
  const rows = chartRows(v);
  const series = keys.map((k) => ({ key: k, label: `${k.toUpperCase()} ${v.sides.find((s) => s.key === k)?.label ?? ""}`, color: COLOR[colors[k] ?? "model-other"] }));
  const categories: Category[] = rows.map((r) => ({ key: r.name, label: r.name, values: r.values }));
  const base = keys[0];
  return (
    <div className="space-y-1">
      <p className="text-xs font-medium">{W.perGroup(v.group_by)}</p>
      <ColumnChart
        label={W.chart(v.group_by, rows.length)}
        categories={categories}
        series={series}
        domain={[0, 100]}
        format={(n) => `${Math.round(n)}%`}
        tick={(n) => `${n}%`}
        lang="fr"
        onPick={(c) => onGroup(c.key)}
        tooltip={(c) => {
          const g = rows.find((r) => r.name === c.key)?.group;
          if (!g) return null;
          const against = new Map(againstBase(g, keys).map((x) => [x.side, x.line]));
          const changed = changedIn(g);
          return (
            <ChartTooltip
              title={g.name}
              lang="fr"
              rows={keys.map((k) => {
                const t = g[k];
                return {
                  key: k,
                  color: COLOR[colors[k] ?? "model-other"],
                  value: t && t.judged ? rate(t) : "—",
                  label: t && t.judged ? `${k.toUpperCase()} · ${tallyLine(t)}` : `${k.toUpperCase()} · ${W.absent}`,
                  note: k !== base && against.get(k) && against.get(k) !== "—" ? `· ${against.get(k)}` : undefined,
                };
              })}
              footer={
                <>
                  {changed.length > 0 ? `${W.differ}${changed.slice(0, 6).map((q) => q.label).join(", ")}${changed.length > 6 ? W.more(changed.length - 6) : ""}` : W.unchanged}
                  <br />
                  {W.clickFor}
                </>
              }
            />
          );
        }}
      />
    </div>
  );
}

export function VersusTable({ v, keys, onGroup }: { v: Versus; keys: readonly SideKey[]; onGroup: (group: string) => void }) {
  const letters = keys.map((k) => k.toUpperCase());
  return (
    <ChartTableFrame>
      <ChartTable
        head={W.head(v.group_by, letters)}
        rows={tableRows(v).map((row) => ({
          key: row.name,
          onOpen: () => onGroup(row.name),
          label: row.name,
          cells: [
            <span key="n" lang="fr" className="text-foreground underline-offset-2 hover:underline">
              {row.name}
            </span>,
            ...row.cells.filter((c) => keys.includes(c.side)).flatMap((c, i) => (i === 0 ? [c.tally, c.rate] : [c.tally, c.rate, c.against ?? "—"])),
            row.changed,
          ],
        }))}
      />
    </ChartTableFrame>
  );
}

// ── 4. What moved, with the target's figures ───────────────────────────────────────────────────────────────────

function Changed({ v, keys, colors, onPick }: { v: Versus; keys: readonly SideKey[]; colors: Colors; onPick: (q: VersusQuestion) => void }) {
  const list = v.changed; // the API's rule for any number of sides: drops against A first
  return (
    <div className="space-y-1 border-t pt-2 text-xs">
      <h3 className="font-medium">{W.changed}</h3>
      {list.length === 0 ? (
        <p className="text-muted-foreground">{W.noChange}</p>
      ) : (
        <ul className="flex flex-wrap gap-1.5" aria-label={W.changedList}>
          {list.map((q) => (
            <li key={q.key}>
              <ActionHint hint={q.text}>
                <Button size="xs" variant="outline" className="font-mono" onClick={() => onPick(q)}>
                  {q.label}
                  <span className="text-muted-foreground">·</span>
                  <Verdicts q={q} keys={keys} colors={colors} />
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
function SideFigures({ v, keys, colors }: { v: Versus; keys: readonly SideKey[]; colors: Colors }) {
  const { Summary } = useTarget();
  return (
    <div className="space-y-2 border-t pt-2 text-xs">
      <h3 className="font-medium">{W.figures}</h3>
      <div className="grid gap-4" style={{ gridTemplateColumns: `repeat(auto-fit, minmax(16rem, 1fr))` }}>
        {keys.map((k) => (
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
  keys,
  colors,
  scale,
  panel,
  onClose,
  onOpen,
}: {
  v: Versus;
  keys: readonly SideKey[];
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
        {group && <PanelBody v={v} keys={keys} colors={colors} scale={scale} group={group} focus={panel?.focus ?? null} onOpen={onOpen} />}
      </SheetContent>
    </Sheet>
  );
}

function PanelBody({
  v,
  keys,
  colors,
  scale,
  group,
  focus,
  onOpen,
}: {
  v: Versus;
  keys: readonly SideKey[];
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
  const against = new Map(againstBase(group, keys).map((x) => [x.side, x.line]));
  return (
    <div className="space-y-3 px-4 pb-6">
      <SheetHeader className="px-0">
        <SheetTitle lang="fr">{group.name}</SheetTitle>
        <SheetDescription className="flex flex-wrap gap-x-4 gap-y-1 text-xs tabular-nums">
          {keys.map((k) => {
            const t = group[k];
            return (
              <span key={k} className="flex items-center gap-1.5">
                <SideName v={v} side={k} colors={colors} /> {t ? tallyLine(t) : "—"}
                {against.get(k) && <span className="font-medium">({W.againstBase(k.toUpperCase(), keys[0].toUpperCase(), against.get(k) as string)})</span>}
              </span>
            );
          })}
        </SheetDescription>
      </SheetHeader>
      {loading && <Skeleton className="h-24" />}
      <ol className="space-y-3">
        {questions.map((q) => (
          <li key={q.key} className={cn("space-y-2 rounded-lg border p-2", q.key === focus && "ring-1 ring-ring/40")}>
            <p className="flex flex-wrap items-baseline gap-x-2 text-xs">
              <span className="font-mono font-medium">{q.label}</span>
              {group.changed.includes(q.key) && <Verdicts q={q} keys={keys} colors={colors} />}
              <span lang="fr" className="min-w-0 flex-1 text-muted-foreground">
                {q.text}
              </span>
            </p>
            <div className="grid gap-3" style={{ gridTemplateColumns: `repeat(auto-fit, minmax(16rem, 1fr))` }}>
              {keys.map((k) => {
                const cell = q[k] ?? null;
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
