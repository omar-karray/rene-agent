"use client";

import { Fragment, useCallback, useMemo, useRef, type ReactNode } from "react";
import { ChevronRight } from "lucide-react";
import { ReneMark } from "@/components/kit/rene-mark";
import { ObjectKey } from "@/components/object-key";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, type Locale } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { createLayoutStore } from "@/lib/layout-store";
import type { PlanNotRanked, PlanView } from "@/lib/plan";
import {
  DEFAULT_PLAN_BLOCKS,
  isBlockFolded,
  parsePlanBlocks,
  PLAN_BLOCKS_KEY,
  togglePlanBlock,
  type PlanFoldId,
} from "@/lib/plan-blocks";
import { COLUMN_WIDTH, type PlanColumn } from "@/lib/plan-columns";
import { budgetShare, planGroups, type PlanGroup, type PlanRow } from "@/lib/plan-rows";
import type { StoryListItem } from "@/lib/product";
import { cn } from "@/lib/utils";
import { useStoryCatalog } from "../_components/catalog";
import { useFeedbackSheet } from "../_components/feedback-sheet";
import { CategoryBadge } from "../_components/plan-parts";
import { IsolatedTag } from "../_components/request-tags";
import { useFlipRows, useLiveList } from "../_components/live/live-text";
import { Num } from "../_components/text";
import { CELL, FeatureRow, ROW, ROW_OPEN, rowOpener } from "./plan-row";

/*
 * The plan's features view (rev 2 « Tableau », design-2/priorisation board 7a): one 40 px row per request under a
 * head that carries René's glyph once (in « Demande » and « Impact »: the titles and the Impact are his), the rows by
 * group (Must, Should, Could: a header with the category's points against its budget), the next-sprint line after
 * the last row above it, then « Pas cet horizon » and « Non classées » folded under one header each. The columns
 * drop with the table's width (`lib/plan-columns.ts`): it never scrolls sideways. The rows are shaped apart
 * (`lib/plan-rows.ts`), so the cards view to come reads the same groups and moves.
 *
 * The folds are kept per browser (`lib/plan-blocks.ts`): the server renders the default, the stored folds take over
 * once hydrated. A live change plays on the rows (`_components/live/`): a request merged or deleted fades out at its
 * place, a new one fades in, a reprioritize slides the rows to their new places, a title René rewrites is typed.
 */

/** A plan row's live key: its request's (« REQ-272 »), as the change memory names it. */
export const planRowKey = (row: PlanRow) => formatKey("request", row.item.request_id);

const FOLDS = createLayoutStore(PLAN_BLOCKS_KEY, parsePlanBlocks, DEFAULT_PLAN_BLOCKS);

/** Which groups are folded, and the toggle their headers call. */
export function usePlanFolds(): { folded: (id: PlanFoldId) => boolean; toggle: (id: PlanFoldId) => void } {
  const state = FOLDS.useLayout();
  const toggle = useCallback((id: PlanFoldId) => FOLDS.write(togglePlanBlock(FOLDS.read(), id)), []);
  return { folded: (id) => isBlockFolded(state, id), toggle };
}

/** The stories of each request (`GET /stories`, the catalogue's cache), by request id, oldest first. */
export function useStoriesByRequest(): ReadonlyMap<number, number[]> {
  const stories = useStoryCatalog();
  return useMemo(() => {
    const by = new Map<number, number[]>();
    for (const story of [...(stories.data ?? [])].sort((a: StoryListItem, b: StoryListItem) => a.story_id - b.story_id)) {
      by.set(story.request_id, [...(by.get(story.request_id) ?? []), story.story_id]);
    }
    return by;
  }, [stories.data]);
}

export function FeaturesTable({
  plan,
  rows,
  cutLine,
  columns,
  locale,
  t,
}: {
  plan: PlanView;
  /** In the order to show (`planRows`): the plan's, or a what-if's after order. */
  rows: readonly PlanRow[];
  /** The next-sprint line: the plan's, or the what-if's after it. */
  cutLine: number;
  columns: readonly PlanColumn[];
  locale: Locale;
  t: Dictionary;
}) {
  const folds = usePlanFolds();
  const sheet = useFeedbackSheet();
  const stories = useStoriesByRequest();
  const openId = sheet?.view?.kind === "request" ? sheet.view.id : null;
  const live = useLiveList(rows, planRowKey);
  const shown = useMemo(() => live.map((r) => r.item), [live]);
  const phases = new Map(live.map((r) => [r.key, r.phase]));
  const groups = planGroups(shown, cutLine, plan.capacity.budgets);
  const table = useRef<HTMLTableElement>(null);
  useFlipRows(table, live.map((r) => r.key).join(" "));
  const n = (value: number) => formatNumber(value, locale);
  return (
    <table ref={table} className="w-full table-fixed border-collapse">
      <PlanColgroup columns={columns} />
      <TableHead columns={columns} t={t} />
      {groups.map((group, index) => {
        const id: PlanFoldId = group.category;
        const folded = folds.folded(id);
        return (
          <tbody key={`${group.category}-${index}`}>
            <GroupHeader
              group={group}
              span={columns.length}
              folded={folded}
              onToggle={() => folds.toggle(id)}
              locale={locale}
              t={t}
            />
            {!folded &&
              group.rows.map((row, i) => (
                <Fragment key={row.item.request_id}>
                  <FeatureRow
                    row={row}
                    columns={columns}
                    open={openId === row.item.request_id}
                    stories={stories.get(row.item.request_id) ?? []}
                    phase={phases.get(planRowKey(row)) ?? "steady"}
                    onWhy={() => sheet?.open({ kind: "request", id: row.item.request_id, focus: "why" })}
                    locale={locale}
                    t={t}
                  />
                  {group.cutAfter === i && <CutLine span={columns.length} points={n(plan.horizon.next_sprint_points)} t={t} />}
                </Fragment>
              ))}
          </tbody>
        );
      })}
      <UnscoredGroup
        items={plan.unscored}
        span={columns.length}
        folded={folds.folded("unscored")}
        onToggle={() => folds.toggle("unscored")}
        t={t}
      />
    </table>
  );
}

/** The columns' widths: fixed ones, the title taking what is left (`table-fixed`). */
export function PlanColgroup({ columns }: { columns: readonly PlanColumn[] }) {
  return (
    <colgroup>
      {columns.map((c) => (
        <col key={c} style={c === "title" ? undefined : { width: COLUMN_WIDTH[c] }} />
      ))}
    </colgroup>
  );
}

const HEAD = "h-8 border-b bg-muted/40 text-left text-xs font-medium text-muted-foreground";

function TableHead({ columns, t }: { columns: readonly PlanColumn[]; t: Dictionary }) {
  const c = t.plan.columns;
  const label: Record<PlanColumn, ReactNode> = {
    position: c.position,
    key: <span className="sr-only">{c.title}</span>,
    title: <ReneHead>{c.title}</ReneHead>,
    riceRank: c.riceRank,
    rice: c.rice,
    reach: c.reach,
    impact: <ReneHead>{c.impact}</ReneHead>,
    confidence: c.confidence,
    effort: c.effort,
    backlog: c.backlog,
    stories: c.stories,
    movement: c.movement,
  };
  return (
    <thead>
      <tr className={HEAD}>
        {columns.map((column) => (
          <th
            key={column}
            scope="col"
            className={cn(CELL, "font-medium", ["position", "riceRank", "rice", "reach", "movement"].includes(column) && "text-right")}
          >
            {label[column]}
          </th>
        ))}
      </tr>
    </thead>
  );
}

/** A column head whose cells René wrote: his glyph once, here, instead of on every row. */
export function ReneHead({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1">
      <ReneMark size={12} tone="current" className="text-ai" />
      {children}
    </span>
  );
}

/**
 * A group's header, its fold button: chevron, the category's tag, its points against its budget (« 55 points ▬ sur
 * 58 »), or for « Pas cet horizon », how many requests and why, with « Afficher » while folded.
 */
function GroupHeader({
  group,
  span,
  folded,
  onToggle,
  locale,
  t,
}: {
  group: PlanGroup;
  span: number;
  folded: boolean;
  onToggle: () => void;
  locale: Locale;
  t: Dictionary;
}) {
  const n = (value: number) => formatNumber(value, locale);
  const { budget } = group;
  return (
    <FoldRow span={span} folded={folded} onToggle={onToggle} t={t} showWords={group.category === "wont"}>
      <CategoryBadge category={group.category} t={t} className="h-5" />
      {budget ? (
        <>
          <Num className="text-muted-foreground">{t.plan.groupPoints(n(budget.points))}</Num>
          <span aria-hidden className="h-1 w-16 overflow-hidden rounded-full bg-muted">
            <span className="block h-full rounded-full bg-foreground/70" style={{ width: `${budgetShare(budget) * 100}%` }} />
          </span>
          <Num className="text-muted-foreground">{t.plan.budgetOf(n(budget.limit))}</Num>
        </>
      ) : (
        <>
          <Num className="text-muted-foreground">{t.plan.groupCount(group.rows.length)}</Num>
          {group.category === "wont" && <span className="truncate text-muted-foreground">{t.plan.wontHint}</span>}
        </>
      )}
    </FoldRow>
  );
}

/** A foldable group's header row: the whole row is its button. */
export function FoldRow({
  span,
  folded,
  onToggle,
  showWords,
  t,
  children,
}: {
  span: number;
  folded: boolean;
  onToggle: () => void;
  /** « Afficher » / « Replier » on the right (the folded-by-default groups). */
  showWords: boolean;
  t: Dictionary;
  children: ReactNode;
}) {
  return (
    <tr className="h-8 border-b bg-muted/20">
      <th scope="colgroup" colSpan={span} className="p-0 text-left text-xs font-normal">
        <button
          type="button"
          aria-expanded={!folded}
          onClick={onToggle}
          className="group flex h-8 w-full min-w-0 items-center gap-2 px-2 outline-none hover:bg-muted/40 focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-inset"
        >
          <ChevronRight
            aria-hidden
            className={cn(
              "size-3.5 shrink-0 text-muted-foreground transition-transform group-hover:text-foreground motion-reduce:transition-none",
              !folded && "rotate-90",
            )}
          />
          {children}
          {showWords && (
            <span className="ml-auto shrink-0 pl-2 font-medium text-foreground">{folded ? t.plan.show : t.plan.hide}</span>
          )}
        </button>
      </th>
    </tr>
  );
}

/** « Ligne du prochain sprint · 32 points au-dessus », dashed, after the last row above it. */
function CutLine({ span, points, t }: { span: number; points: string; t: Dictionary }) {
  return (
    <tr aria-hidden className="h-6">
      <td colSpan={span} className="relative px-2">
        <span className="absolute inset-x-2 top-1/2 border-t border-dashed border-info" />
        <span className="relative ml-6 bg-background px-2 font-mono text-[11px] text-info">{t.plan.cutLine(points)}</span>
      </td>
    </tr>
  );
}

/** « Non classées · 2 demandes · Afficher », then each with its reason. */
function UnscoredGroup({
  items,
  span,
  folded,
  onToggle,
  t,
}: {
  items: readonly PlanNotRanked[];
  span: number;
  folded: boolean;
  onToggle: () => void;
  t: Dictionary;
}) {
  if (items.length === 0) return null;
  return (
    <tbody>
      <FoldRow span={span} folded={folded} onToggle={onToggle} t={t} showWords>
        <span className="font-medium text-foreground">{t.plan.unscored}</span>
        <Num className="text-muted-foreground">{t.plan.groupCount(items.length)}</Num>
      </FoldRow>
      {!folded && <UnscoredRows items={items} span={span} t={t} />}
    </tbody>
  );
}

/** The requests the plan cannot place yet, each with why; a row opens its request. */
export function UnscoredRows({ items, span, t }: { items: readonly PlanNotRanked[]; span: number; t: Dictionary }) {
  const sheet = useFeedbackSheet();
  const openId = sheet?.view?.kind === "request" ? sheet.view.id : null;
  return items.map((r) => (
    <tr
      key={r.request_id}
      tabIndex={0}
      data-panel-trigger=""
      aria-label={t.objects.panel.openRequest(r.title)}
      {...rowOpener(() => sheet?.open({ kind: "request", id: r.request_id }))}
      className={cn(ROW, "cursor-pointer outline-none", openId === r.request_id && ROW_OPEN)}
    >
      <td colSpan={span} className={cn(CELL, "max-w-0")}>
        <span className="flex min-w-0 items-center gap-2">
          <ObjectKey type="request" id={r.request_id} className="w-16 shrink-0 text-xs" />
          <span className="truncate" lang="fr">
            {r.title}
          </span>
          <span className="shrink-0 text-xs text-muted-foreground">· {t.plan.reasons[r.reason]}</span>
          {r.theme_id == null && <IsolatedTag t={t} />}
        </span>
      </td>
    </tr>
  ));
}
