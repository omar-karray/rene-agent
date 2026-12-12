"use client";

import { useEffect, useMemo, useState, type KeyboardEvent, type ReactNode } from "react";
import { CircleAlert, Columns3, ListOrdered, Play, RotateCw, Table2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { ChangeView } from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import type { Locale } from "@/lib/i18n/locale";
import type { ChangeInput, MoveView, PlanView, PreviewView } from "@/lib/plan";
import { planBlockCounts } from "@/lib/plan-blocks";
import { bugColumns, committedForm, MEDIUM, planColumns } from "@/lib/plan-columns";
import { planRows, staleRows } from "@/lib/plan-rows";
import { createLayoutStore } from "@/lib/layout-store";
import { DEFAULT_PLAN_LAYOUT, parsePlanLayout, PLAN_LAYOUTS, PLAN_VIEW_KEY, SWITCH_WORDS, type PlanLayout } from "@/lib/plan-view";
import { cn } from "@/lib/utils";
import { PinnedOverCapacity } from "../_components/plan-pin";
import { BugsTable } from "./bugs-view";
import { CapacityHead } from "./horizon-card";
import { FeaturesTable, PlanColgroup, UnscoredRows } from "./plan-blocks";
import { BugCards, PlanCards, PlanCardsLoading, type CardsWhatIf } from "./plan-cards";
import { useWidth } from "./use-width";
import { AppliedBar, WhatIfBar } from "./what-if-bar";

/*
 * The plan's frame (rev 2 « Tableau »): one bordered surface that fills the height left under the toolbar and scrolls
 * inside, its head staying in view: the capacity head, the simulation docked under it while one runs (its frame then
 * dashed in the simulation's blue), the view bar (features, bugs with their S1, not ranked; the plan's sort and the
 * « Tableau / Cartes » switch on the right), then the view's body: the table, or the cards (`plan-cards.tsx`). The
 * switch swaps the body only: an open panel and a running what-if stay. Also its three other states: loading
 * (skeletons in the body's shape), no run yet (one sentence and the run button), and the plan not answering
 * (« Réessayer »).
 */

/** The PO's body, table or cards, kept per browser (`lib/plan-view.ts`). */
const LAYOUT = createLayoutStore<PlanLayout>(PLAN_VIEW_KEY, parsePlanLayout, DEFAULT_PLAN_LAYOUT);
const setLayout = (layout: PlanLayout) => LAYOUT.write(layout);

const NO_MOVES: ReadonlyMap<number, MoveView> = new Map();

export type PlanViewId = "features" | "bugs" | "unscored";

/** A simulation as the frame shows it: what is tried, code's answer, and the ways out. */
export type Simulation = {
  changes: ChangeInput[];
  trialHorizon: number | null;
  fromChat: boolean;
  preview: PreviewView | undefined;
  previewError: Error | null;
  moves: ReadonlyMap<number, MoveView>;
  onDrop: (requestId: number) => void;
  onDiscard: () => void;
  onApplied: (entries: ChangeView[]) => void;
};

const FRAME = "flex flex-col overflow-hidden rounded-xl border bg-background";
const BOTTOM_GAP = 24; // px kept under the frame
const MIN_HEIGHT = 384;

/**
 * The frame's height: what is left of the window under its top at the page's top, at least `MIN_HEIGHT`; measured
 * again when the window or what sits above changes. null until measured (the server renders it at its content's).
 */
function useFillHeight(): [(node: HTMLElement | null) => void, number | null] {
  const [node, setNode] = useState<HTMLElement | null>(null);
  const [height, setHeight] = useState<number | null>(null);
  useEffect(() => {
    if (!node) return;
    const measure = () => {
      const top = node.getBoundingClientRect().top + window.scrollY;
      setHeight(Math.max(MIN_HEIGHT, Math.round(window.innerHeight - top - BOTTOM_GAP)));
    };
    measure();
    window.addEventListener("resize", measure);
    const above = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    if (node.parentElement) above?.observe(node.parentElement);
    return () => {
      window.removeEventListener("resize", measure);
      above?.disconnect();
    };
  }, [node]);
  return [setNode, height];
}

export function PlanFrame({
  plan,
  reloading,
  trial,
  simulation,
  applied,
  onAppliedDone,
  staleOnly,
  whatIf,
  onRun,
  running,
  locale,
  t,
}: {
  plan: PlanView;
  /** Another lens is loading: the previous plan stays, dimmed. */
  reloading: boolean;
  /** The plan under a trial horizon, for the meter. */
  trial: PlanView | null;
  simulation: Simulation | null;
  /** The corrections just applied, while « Annuler » is offered. */
  applied: ChangeView[] | null;
  onAppliedDone: () => void;
  /** Only the requests judged before the latest feedback (« 13 à revoir »). */
  staleOnly: boolean;
  /** The page's what-if, for a card dropped on another column. */
  whatIf: CardsWhatIf;
  onRun: () => void;
  running: boolean;
  locale: Locale;
  t: Dictionary;
}) {
  const [view, setView] = useState<PlanViewId>("features");
  const layout = LAYOUT.useLayout();
  const [fill, height] = useFillHeight();
  const [measure, width] = useWidth<HTMLDivElement>();
  const moves = simulation?.moves ?? NO_MOVES;
  const rows = useMemo(() => {
    const all = planRows(plan.features, moves);
    return staleOnly ? staleRows(all) : all;
  }, [plan.features, moves, staleOnly]);
  const cutLine = staleOnly ? 0 : (simulation?.preview?.cut_line_after ?? plan.cut_line);
  const empty = plan.run === null && plan.features.length === 0;
  return (
    <div
      ref={(node) => {
        fill(node);
        measure(node);
      }}
      style={height === null ? undefined : { height }}
      aria-busy={reloading}
      className={cn(
        FRAME,
        simulation && "border-dashed border-info-line",
        reloading && "opacity-60 transition-opacity",
      )}
    >
      <CapacityHead plan={plan} trial={trial} committed={committedForm(width)} locale={locale} t={t} />
      {simulation ? (
        <WhatIfBar
          plan={plan}
          changes={simulation.changes}
          trialHorizon={simulation.trialHorizon}
          fromChat={simulation.fromChat}
          preview={simulation.preview}
          previewError={simulation.previewError}
          onDrop={simulation.onDrop}
          onDiscard={simulation.onDiscard}
          onApplied={simulation.onApplied}
          locale={locale}
          t={t}
        />
      ) : (
        applied && <AppliedBar entries={applied} onDone={onAppliedDone} t={t} />
      )}
      <PinnedOverCapacity view={plan} locale={locale} t={t} className="px-4 pb-2" />
      <ViewBar
        plan={plan}
        view={view}
        onView={setView}
        sortedBy={width === null || width >= MEDIUM}
        switchWords={width === null || width >= SWITCH_WORDS}
        layout={layout}
        t={t}
      />
      {layout === "cards" && view !== "unscored" ? (
        <div className="min-h-0 flex-1 border-t">
          {view === "bugs" ? (
            <BugCards bugs={plan.bugs} out={plan.bugs_out ?? []} t={t} />
          ) : empty ? (
            <NoRun onRun={onRun} running={running} t={t} />
          ) : plan.features.length === 0 ? (
            <p className="p-5 text-sm text-muted-foreground">{t.plan.empty}</p>
          ) : (
            <PlanCards
              plan={plan}
              rows={rows}
              moves={moves}
              horizon={trial?.horizon ?? plan.horizon}
              trial={trial !== null}
              whatIf={whatIf}
              onSeeBugs={() => setView("bugs")}
              locale={locale}
              t={t}
            />
          )}
        </div>
      ) : (
        <div className="min-h-0 flex-1 overflow-y-auto [&_thead_th]:sticky [&_thead_th]:top-0 [&_thead_th]:z-10 [&_thead_th]:bg-[color-mix(in_oklab,var(--color-muted)_40%,var(--color-background))]">
          {view === "features" ? (
            empty ? (
              <NoRun onRun={onRun} running={running} t={t} />
            ) : plan.features.length === 0 ? (
              <p className="p-5 text-sm text-muted-foreground">{t.plan.empty}</p>
            ) : (
              <FeaturesTable plan={plan} rows={rows} cutLine={cutLine} columns={planColumns(width)} locale={locale} t={t} />
            )
          ) : view === "bugs" ? (
            <BugsTable bugs={plan.bugs} out={plan.bugs_out ?? []} columns={bugColumns(width)} width={width} locale={locale} t={t} />
          ) : (
            <table className="w-full table-fixed border-collapse">
              <tbody>
                <UnscoredRows items={plan.unscored} span={1} t={t} />
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * The view bar: « Fonctionnalités 55 », « Bugs 19 · 11 S1 » (the S1 in red, seen at arrival), « Non classées 2 »;
 * on the right, how the plan sorts, then the « Tableau / Cartes » switch.
 */
function ViewBar({
  plan,
  view,
  onView,
  sortedBy,
  switchWords,
  layout,
  t,
}: {
  plan: PlanView;
  view: PlanViewId;
  onView: (view: PlanViewId) => void;
  sortedBy: boolean;
  /** The switch's words beside its glyphs (from 1 000 px of content). */
  switchWords: boolean;
  layout: PlanLayout;
  t: Dictionary;
}) {
  const counts = planBlockCounts(plan);
  const v = t.plan.views;
  const tab = (id: PlanViewId, label: string, count: number, hint: string | undefined, extra?: ReactNode) => (
    <button
      type="button"
      role="tab"
      aria-selected={view === id}
      onClick={() => onView(id)}
      title={hint}
      className={cn(
        "inline-flex h-7 items-center gap-1.5 rounded-md px-2.5 text-xs font-medium outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
        view === id ? "bg-background text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground",
      )}
    >
      {label}
      <span className="font-mono text-[11px] font-normal text-muted-foreground tabular-nums">{count}</span>
      {extra}
    </button>
  );
  return (
    <div className="flex items-center gap-3 px-4 py-2">
      <div role="tablist" aria-label={v.label} className="inline-flex items-center gap-0.5 rounded-lg border bg-muted/40 p-0.5">
        {tab("features", v.features, counts.features, t.plan.featuresHint)}
        {tab(
          "bugs",
          v.bugs,
          counts.bugs,
          t.plan.bugsHint,
          counts.s1 > 0 && (
            <>
              <span className="text-muted-foreground" aria-hidden>
                ·
              </span>
              <span className="font-mono text-[11px] font-semibold text-bad tabular-nums">{t.plan.bugsNowShort(counts.s1)}</span>
            </>
          ),
        )}
        {counts.unscored > 0 && tab("unscored", v.unscored, counts.unscored, t.plan.unscoredHint)}
      </div>
      {sortedBy && <span className="ml-auto truncate text-xs text-muted-foreground">{t.plan.sortedBy}</span>}
      <LayoutSwitch layout={layout} words={switchWords} className={sortedBy ? undefined : "ml-auto"} t={t} />
    </div>
  );
}

const LAYOUT_GLYPH: Record<PlanLayout, typeof Table2> = { table: Table2, cards: Columns3 };

/**
 * « Tableau / Cartes »: a segmented radiogroup (← → move between the two, as the view tabs), the chosen segment on the
 * background with a hairline; its words from 1 000 px of content, its glyphs alone under (tooltip and label).
 */
export function LayoutSwitch({
  layout,
  words,
  className,
  t,
}: {
  layout: PlanLayout;
  words: boolean;
  className?: string;
  t: Dictionary;
}) {
  const v = t.plan.view;
  const step = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    const next = PLAN_LAYOUTS[(PLAN_LAYOUTS.indexOf(layout) + (event.key === "ArrowRight" ? 1 : PLAN_LAYOUTS.length - 1)) % PLAN_LAYOUTS.length];
    setLayout(next);
    event.currentTarget.querySelector<HTMLElement>(`[data-layout='${next}']`)?.focus();
  };
  return (
    <div
      role="radiogroup"
      aria-label={v.label}
      data-slot="layout-switch"
      onKeyDown={step}
      className={cn("inline-flex h-7 shrink-0 items-center gap-0.5 rounded-lg bg-muted p-0.5", className)}
    >
      {PLAN_LAYOUTS.map((id) => {
        const Icon = LAYOUT_GLYPH[id];
        const chosen = layout === id;
        const segment = (
          <button
            key={id}
            type="button"
            role="radio"
            aria-checked={chosen}
            aria-label={words ? undefined : v[id]}
            tabIndex={chosen ? 0 : -1}
            data-layout={id}
            onClick={() => setLayout(id)}
            className={cn(
              "inline-flex h-6 items-center gap-1.5 rounded-md text-xs font-medium outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
              words ? "px-2" : "w-7 justify-center",
              chosen ? "bg-background text-foreground ring-1 ring-border" : "text-muted-foreground hover:text-foreground",
            )}
          >
            <Icon aria-hidden className="size-3.5" />
            {words && v[id]}
          </button>
        );
        return words ? (
          segment
        ) : (
          <Tooltip key={id}>
            <TooltipTrigger asChild>{segment}</TooltipTrigger>
            <TooltipContent side="bottom">{v[id]}</TooltipContent>
          </Tooltip>
        );
      })}
    </div>
  );
}

/** No run yet: the plan cannot rank. One sentence and the run button (the toolbar stays real above). */
function NoRun({ onRun, running, t }: { onRun: () => void; running: boolean; t: Dictionary }) {
  return (
    <div className="flex flex-col items-center gap-3 px-6 py-16 text-center">
      <ListOrdered className="size-5 text-muted-foreground" aria-hidden />
      <p className="text-sm text-muted-foreground">{t.plan.noRun}</p>
      <Button variant="outline" onClick={onRun} disabled={running}>
        <Play aria-hidden />
        {t.plan.run}
      </Button>
    </div>
  );
}

/** Loading: skeletons in the body's shape (the table's head then rows, or the cards' columns), not one grey block. */
export function PlanFrameLoading({ t }: { t: Dictionary }) {
  const [measure, width] = useWidth<HTMLDivElement>();
  const layout = LAYOUT.useLayout();
  const columns = planColumns(width);
  if (layout === "cards") {
    return (
      <div ref={measure} className={cn(FRAME, "h-[600px]")} aria-busy aria-label={t.common.loading}>
        <div className="flex flex-col gap-3 px-4 pt-4 pb-3">
          <Skeleton className="h-3 w-2/5" />
          <Skeleton className="h-2 w-full" />
        </div>
        <div className="flex items-center gap-3 px-4 py-2">
          <Skeleton className="h-7 w-64" />
          <LayoutSwitch layout={layout} words={width === null || width >= SWITCH_WORDS} className="ml-auto" t={t} />
        </div>
        <div className="min-h-0 flex-1 border-t">
          <PlanCardsLoading />
        </div>
      </div>
    );
  }
  return (
    <div ref={measure} className={FRAME} aria-busy aria-label={t.common.loading}>
      <div className="flex flex-col gap-3 px-4 pt-4 pb-3">
        <Skeleton className="h-3 w-2/5" />
        <Skeleton className="h-2 w-full" />
      </div>
      <table className="w-full table-fixed border-collapse">
        <PlanColgroup columns={columns} />
        <thead>
          <tr className="h-8 border-y bg-muted/40 text-left text-xs text-muted-foreground">
            {columns.map((c) => (
              <th key={c} scope="col" className="px-2 font-medium">
                {c === "key" ? null : t.plan.columns[c === "title" ? "title" : (c as Exclude<typeof c, "key">)]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Array.from({ length: 7 }, (_, i) => (
            <tr key={i} className="h-10 border-b last:border-b-0">
              {columns.map((c) => (
                <td key={c} className="px-2">
                  <Skeleton className={cn("h-2.5", c === "title" ? (i % 2 ? "w-3/5" : "w-4/5") : "w-3/4")} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** The plan did not answer: the frame says it, that nothing is lost, and offers « Réessayer ». */
export function PlanFrameError({ error, onRetry, t }: { error: Error; onRetry: () => void; t: Dictionary }) {
  return (
    <div role="alert" className={cn(FRAME, "gap-2 p-6")}>
      <p className="flex items-center gap-2 font-medium text-bad">
        <CircleAlert className="size-4" aria-hidden />
        {t.plan.loadFailed}
      </p>
      <p className="text-sm text-muted-foreground">{t.plan.loadFailedHint}</p>
      <div className="flex items-center gap-3 pt-1">
        <Button variant="outline" size="sm" onClick={onRetry}>
          <RotateCw aria-hidden />
          {t.plan.retry}
        </Button>
        <details className="text-xs text-muted-foreground">
          <summary className="cursor-pointer">{t.common.technicalDetail}</summary>
          <p className="mt-1" lang="en">
            {error.message}
          </p>
        </details>
      </div>
    </div>
  );
}
