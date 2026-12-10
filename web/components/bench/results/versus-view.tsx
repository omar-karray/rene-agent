"use client";

/**
 * The comparison, drawn: two sides, question by question. One line per side (its name, description and variants,
 * code's tally and rate, the PO's grades beside), the difference « B against A »; the chart or table per group;
 * « What changed », the questions whose verdicts differ, each with both verdicts and both grades; and the target's own
 * figures per side (René: tool use, routes, code's gates). Every click opens the side panel in place.
 */
import { useState, type ReactNode } from "react";
import type { Grade } from "../api";
import { BENCH } from "../dictionary";
import { GradeMark } from "../marks";
import { useTarget } from "../target";
import { sideColors, type ModelColor } from "./colors";
import { gradesLine } from "./format";
import { CARD, ViewSwitch, type View } from "./parts";
import { SideFacts, SideName, Verdicts } from "./versus-marks";
import { VersusChart, VersusTable } from "./versus-chart";
import { diffLine, rate, tallyLine } from "./versus";
import { SIDE_KEYS, type SideKey, type Versus, type VersusQuestion } from "./types";

const W = BENCH.results.versus;

/** The comparison's frame: its title and hint, the picker, then whatever the page has to show (the view, a wait). */
export function VersusFrame({ picker, children }: { picker: ReactNode; children: ReactNode }) {
  return (
    <section aria-label={W.title} className={`${CARD} space-y-3`}>
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 className="text-sm font-medium">{W.title}</h2>
        <p className="min-w-0 flex-1 text-xs text-muted-foreground">{W.hint}</p>
      </header>
      {picker}
      {children}
    </section>
  );
}

export function VersusView({
  v,
  scale,
  onGroup,
  onQuestion,
  view,
}: {
  v: Versus;
  scale: Grade[];
  onGroup: (group: string) => void;
  onQuestion: (q: VersusQuestion) => void;
  view?: View;
}) {
  const colors = sideColors(v.sides);
  return (
    <>
      <SummaryLines v={v} colors={colors} />
      {v.groups.length === 0 ? (
        <p className="text-xs text-muted-foreground">{W.nothing}</p>
      ) : (
        <ChartOrTable v={v} colors={colors} onGroup={onGroup} view={view} />
      )}
      <Changed v={v} colors={colors} scale={scale} onPick={onQuestion} />
      <SideFigures v={v} colors={colors} />
    </>
  );
}

function SummaryLines({ v, colors }: { v: Versus; colors: Record<SideKey, ModelColor> }) {
  return (
    <div className="space-y-1 text-xs" aria-label={W.tallies}>
      <ul className="space-y-0.5">
        {SIDE_KEYS.map((k) => {
          const grades = gradesLine(v.totals[k].grades);
          return (
            <li key={k} className="flex flex-wrap items-center gap-x-2 gap-y-0.5 tabular-nums">
              <span className="font-mono text-muted-foreground">{k.toUpperCase()}</span>
              <span className="font-medium">
                <SideName v={v} side={k} colors={colors} />
              </span>
              <SideFacts v={v} side={k} />
              <span>{tallyLine(v.totals[k])}</span>
              <span className="text-muted-foreground">({rate(v.totals[k])})</span>
              {grades && <span className="text-violet-700 dark:text-violet-300">{grades}</span>}
            </li>
          );
        })}
      </ul>
      <p className="font-medium">{W.against(diffLine(v.diff))}</p>
      <p className="text-muted-foreground">{W.line(v.line, v.group_by)}</p>
    </div>
  );
}

function ChartOrTable({
  v,
  colors,
  onGroup,
  view: initial = "chart",
}: {
  v: Versus;
  colors: Record<SideKey, ModelColor>;
  onGroup: (group: string) => void;
  view?: View;
}) {
  const [view, setView] = useState<View>(initial);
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
        <span className="flex-1 text-muted-foreground">{W.chartNote(v.group_by)}</span>
        <ViewSwitch label={BENCH.results.view.label(W.title)} view={view} onView={setView} />
      </div>
      {view === "chart" ? <VersusChart v={v} colors={colors} onGroup={onGroup} /> : <VersusTable v={v} onGroup={onGroup} />}
    </figure>
  );
}

function Changed({
  v,
  colors,
  scale,
  onPick,
}: {
  v: Versus;
  colors: Record<SideKey, ModelColor>;
  scale: Grade[];
  onPick: (q: VersusQuestion) => void;
}) {
  return (
    <div className="space-y-1 border-t pt-2 text-xs">
      <h3 className="font-medium">{W.changed}</h3>
      {v.changed.length === 0 ? (
        <p className="text-muted-foreground">{W.noChanged}</p>
      ) : (
        <ul className="flex flex-wrap gap-1.5" aria-label={W.changedLabel}>
          {v.changed.map((q) => (
            <li key={q.key}>
              <button
                type="button"
                onClick={() => onPick(q)}
                title={q.text}
                className="inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 hover:bg-muted"
              >
                <span className="font-mono">{q.label}</span>
                <span className="text-muted-foreground">·</span>
                <Verdicts q={q} colors={colors} />
                {SIDE_KEYS.map((k) => (
                  <GradeMark key={k} grade={q[k]?.grade} scale={scale} />
                ))}
                <span lang="fr" className="text-muted-foreground">
                  {q.group}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function SideFigures({ v, colors }: { v: Versus; colors: Record<SideKey, ModelColor> }) {
  const target = useTarget();
  if (!SIDE_KEYS.some((k) => v.target[k])) return null;
  return (
    <div className="space-y-2 border-t pt-2 text-xs">
      <h3 className="font-medium">{W.figures(target.name)}</h3>
      <div className="grid gap-4 lg:grid-cols-2">
        {SIDE_KEYS.map((k) => (
          <div key={k} className="min-w-0 space-y-1">
            <p className="font-medium">
              <span className="mr-1.5 font-mono text-muted-foreground">{k.toUpperCase()}</span>
              <SideName v={v} side={k} colors={colors} />
            </p>
            {v.target[k] ? <target.Summary figures={v.target[k] ?? null} /> : <p className="text-muted-foreground">{BENCH.results.figures.none}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}
