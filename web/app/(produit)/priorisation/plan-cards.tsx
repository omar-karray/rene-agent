"use client";

import { useMemo, useRef, type ReactNode, type RefObject } from "react";
import { Bug, ChevronRight } from "lucide-react";
import { Board, useBoard } from "@/components/kit/board/board";
import { BoardColumn, ColumnHead } from "@/components/kit/board/column";
import { BoardItem, GhostSlot } from "@/components/kit/board/item";
import { NO_REORDER, type BoardColumnModel, type BoardItemModel, type BoardWords, type DropOutcome } from "@/components/kit/board/model";
import { Skeleton } from "@/components/ui/skeleton";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, formatPercent, type Locale } from "@/lib/i18n/locale";
import { MAX_CHANGES, type BugItem, type Draft, type FeatureItem, type HorizonView, type MoveView, type PlanView } from "@/lib/plan";
import { planBlockCounts } from "@/lib/plan-blocks";
import {
  BUG_CARD_COLUMNS,
  CARD_COLUMNS,
  CARDS_SCROLL,
  bugCardColumns,
  cardColumnOf,
  cardColumns,
  cardHeads,
  cardSize,
  columnWidth,
  dropChange,
  dropVerdict,
  type CardColumn,
  type CardEntry,
  type DropRefusal,
} from "@/lib/plan-cards";
import type { PlanRow } from "@/lib/plan-rows";
import { cn } from "@/lib/utils";
import { useFeedbackSheet } from "../_components/feedback-sheet";
import { useFlipRows, useLiveList } from "../_components/live/live-text";
import { BugCard, PlanCard } from "../_components/plan-card";
import { planRowKey, usePlanFolds, useStoriesByRequest } from "./plan-blocks";
import { useWidth } from "./use-width";

/*
 * The plan in cards, C1 « Horizon » (design-2/priorisation-cards, the owner's pick of 2026-12-12): three columns along
 * time on the kit board (ADR-124). « Prochain sprint » (above code's line, its capacity in the head), « Ensuite » (the
 * rest of the horizon), « Pas cet horizon » (foldable, compact cards); the cards in code's order inside each, never
 * sorted here; the bug reserve at the foot of the first two, which opens the bugs view.
 *
 * Every column keeps code's order (`reorder: false`): a drop never sets a rank. A drop on another column opens the
 * page's what-if with the one change that column means (`dropChange`: the pin, or the MoSCoW ceiling), the same
 * simulation the panel's « Simuler » writes: code's preview moves the cards, the moved card keeps its moved look and
 * leaves a ghost slot where it was until « Abandonner » or « Appliquer ». A drop in its own column springs back with
 * the hint that the rank is code's. Keyboard: the kit's keys (Space picks up, ← → between columns, Space or Enter
 * drops, Escape puts back); Enter on a card at rest opens its request, as a table row does.
 *
 * A live change plays on the cards as on the table's rows: a request that goes fades out at its place, a new one fades
 * in, a reprioritize slides the cards to their new places (FLIP), a title René rewrites is typed.
 */

/** The page's simulation as a drop reads it: what is tried, whether it has room, and how to try one more change. */
export type CardsWhatIf = {
  drafts: ReadonlyMap<number, Draft>;
  full: boolean;
  /** A drop's change joins the simulation (`null`: the drop took the card back to its own column: its drop withdrawn). */
  onTry: (requestId: number, change: Draft | null) => void;
};

type Columns = Record<CardColumn, CardEntry[]>;

const BOARD = "h-full items-stretch gap-3 p-3";
const SCROLLING = "snap-x snap-mandatory scroll-px-3";

export function PlanCards({
  plan,
  rows,
  moves,
  horizon,
  trial,
  whatIf,
  onSeeBugs,
  locale,
  t,
}: {
  plan: PlanView;
  /** In the order to show (`planRows`): the plan's, or a what-if's after order. */
  rows: readonly PlanRow[];
  moves: ReadonlyMap<number, MoveView>;
  /** The horizon the heads say: a trial's while one runs, else the plan's. */
  horizon: HorizonView;
  /** A trial horizon runs: « Ensuite » says the tried sprints, dashed. */
  trial: boolean;
  whatIf: CardsWhatIf;
  onSeeBugs: () => void;
  locale: Locale;
  t: Dictionary;
}) {
  const c = t.plan.cards;
  const sheet = useFeedbackSheet();
  const stories = useStoriesByRequest();
  const folds = usePlanFolds();
  const [measure, width] = useWidth<HTMLDivElement>();
  const root = useRef<HTMLDivElement>(null);
  const openId = sheet?.view?.kind === "request" ? sheet.view.id : null;

  const live = useLiveList(rows, planRowKey);
  const shown = useMemo(() => live.map((r) => r.item), [live]);
  const phases = new Map(live.map((r) => [r.key, r.phase]));
  const columns: Columns = useMemo(() => cardColumns(shown, moves), [shown, moves]);
  const heads = cardHeads(columns, horizon);
  useFlipRows(root, CARD_COLUMNS.map((id) => columns[id].map((e) => (e.kind === "card" ? planRowKey(e.row) : "ghost")).join(",")).join("|"));

  const byId = useMemo(() => new Map(plan.features.map((f) => [String(f.request_id), f])), [plan.features]);
  const items = useMemo<BoardItemModel[]>(
    () =>
      CARD_COLUMNS.flatMap((column) =>
        columns[column].flatMap((e) => (e.kind === "card" ? [{ id: String(e.row.item.request_id), column }] : [])),
      ),
    [columns],
  );
  const names: Record<CardColumn, string> = {
    next: c.next,
    then: heads.then.sprints ? `${c.then} · ${c.thenSprints(heads.then.sprints.from, heads.then.sprints.to)}` : c.then,
    wont: t.plan.category.wont,
  };

  const { drafts, full, onTry } = whatIf;
  const boardColumns = useMemo<BoardColumnModel<DropRefusal>[]>(
    () =>
      CARD_COLUMNS.map((to) => ({
        id: to,
        reorder: false,
        accepts: (model) => {
          const item = byId.get(model.id);
          if (!item) return "unchanged";
          // Back to its own column while its drop is tried: the drop withdrawn.
          if (to === cardColumnOf(item) && drafts.has(item.request_id)) return true;
          return dropVerdict(item, model.column as CardColumn, to, { full, has: drafts.has(item.request_id) });
        },
      })),
    [byId, drafts, full],
  );
  const words = useBoardWords(byId, names, t);

  const onDrop = (outcome: DropOutcome<DropRefusal>) => {
    if (outcome.kind !== "moved") return;
    const item = byId.get(outcome.itemId);
    if (!item) return;
    const to = outcome.to as CardColumn;
    if (to === cardColumnOf(item) && drafts.has(item.request_id)) {
      onTry(item.request_id, null);
      return;
    }
    const change = dropChange(item, outcome.from as CardColumn, to);
    if (change) onTry(item.request_id, change);
  };

  const scrolling = width !== null && width < CARDS_SCROLL;
  const wontFolded = folds.folded("cards_wont");
  const share = columnWidth(width, wontFolded ? 2 : 3);
  const open = (id: number) => sheet?.open({ kind: "request", id, focus: "why" });
  const s1 = planBlockCounts(plan).s1;
  const reserve = (column: CardColumn) => (
    <ReserveBand share={formatPercent(horizon.reserve_share, locale)} s1={column === "next" ? s1 : 0} onSeeBugs={onSeeBugs} t={t} />
  );

  const cards = (column: CardColumn) =>
    columns[column].map((entry) => {
      if (entry.kind === "ghost") {
        return <GhostSlot key={`ghost-${entry.requestId}`}>{c.ghost(entry.key, entry.position)}</GhostSlot>;
      }
      const { row } = entry;
      const key = planRowKey(row);
      const id = row.item.request_id;
      return (
        <BoardItem key={key} id={String(id)} moved={row.move !== null || drafts.has(id)} onOpen={() => open(id)}>
          <PlanCard
            row={row}
            size={cardSize(column, scrolling ? null : share)}
            open={openId === id}
            stories={stories.get(id) ?? []}
            crossed={moves.get(id)?.crossed ?? null}
            phase={phases.get(key) ?? "steady"}
            onWhy={() => open(id)}
            locale={locale}
            t={t}
          />
        </BoardItem>
      );
    });

  const width3 = scrolling ? "w-68 snap-start" : "w-auto min-w-0 flex-1 basis-0";
  return (
    <div ref={measure} className="relative h-full min-h-0">
      <div ref={root} role="region" aria-label={c.label} className="h-full">
        <Board
          columns={boardColumns}
          items={items}
          words={words}
          onDrop={onDrop}
          overlay={(model) => {
            const row = shown.find((r) => String(r.item.request_id) === model.id);
            return row ? (
              <div style={{ width: scrolling || share === null ? 256 : share - 16 }}>
                <PlanCard row={row} size="comfortable" open={false} stories={stories.get(row.item.request_id) ?? []} onWhy={() => undefined} lifted locale={locale} t={t} />
              </div>
            ) : null;
          }}
          className={cn(BOARD, scrolling && SCROLLING)}
        >
          <BoardColumn
            id="next"
            scroll
            className={width3}
            head={
              <ColumnHead title={names.next} count={heads.next.count} aside={c.budget(formatNumber(heads.next.budget, locale))} />
            }
            note={<ColumnNote>{c.nextNote}</ColumnNote>}
            dropNote={<DropNote to="next" byId={byId} t={t} />}
            foot={reserve("next")}
          >
            {cards("next")}
          </BoardColumn>
          <BoardColumn
            id="then"
            scroll
            className={cn(width3, trial && "outline-1 -outline-offset-1 outline-info-line outline-dashed")}
            head={<ColumnHead title={names.then} count={heads.then.count} />}
            note={<ColumnNote>{c.thenNote}</ColumnNote>}
            dropNote={<DropNote to="then" byId={byId} t={t} />}
            foot={reserve("then")}
          >
            {cards("then")}
          </BoardColumn>
          <BoardColumn
            id="wont"
            scroll
            folded={wontFolded}
            className={width3}
            head={
              <ColumnHead
                title={names.wont}
                count={wontFolded ? t.plan.groupCount(heads.wont.count) : heads.wont.count}
                fold={{
                  folded: wontFolded,
                  label: wontFolded ? c.unfold(names.wont) : c.fold(names.wont),
                  onToggle: () => folds.toggle("cards_wont"),
                }}
              />
            }
            note={<ColumnNote>{c.wontNote}</ColumnNote>}
            dropNote={<DropNote to="wont" byId={byId} t={t} />}
          >
            {cards("wont")}
          </BoardColumn>
        </Board>
      </div>
      {scrolling && <NextColumn root={root} t={t} />}
    </div>
  );
}

/** The screen reader's words of a drag, from the dictionary; a card is named by its key and title. */
function useBoardWords(byId: ReadonlyMap<string, FeatureItem>, names: Record<CardColumn, string>, t: Dictionary): BoardWords<DropRefusal> {
  const c = t.plan.cards;
  const b = c.board;
  const { next, then, wont } = names;
  return useMemo(() => {
    const columnNames: Record<string, string> = { next, then, wont };
    return {
      roleDescription: b.roleDescription,
      instructions: b.instructions,
      itemName: (item) => {
        const f = byId.get(item.id);
        return f ? c.openCard(f.key, f.title) : item.id;
      },
      columnName: (column) => columnNames[column.id] ?? column.id,
      refusal: (reason) => (reason === NO_REORDER ? c.rankIsCode : reason === "full" ? t.plan.whatIf.tooMany(MAX_CHANGES) : c.unchanged),
      pickedUp: (at) => b.pickedUp(at.item, at.position, at.total, at.column),
      overPosition: (at) => b.overPosition(at.item, at.position, at.total, at.column),
      overColumn: (item, column) => b.overColumn(item, column),
      overRefused: (item, column, refusal) => b.overRefused(item, column, refusal),
      moved: (item, _from, to) => b.moved(item, to),
      reordered: (at) => b.overPosition(at.item, at.position, at.total, at.column),
      refused: (item, refusal) => b.refused(item, refusal),
      cancelled: (at) => b.cancelled(at.item, at.position, at.total, at.column),
    };
  }, [byId, next, then, wont, b, c, t]);
}

function ColumnNote({ children }: { children: ReactNode }) {
  return <p className="text-xs leading-4 text-muted-foreground">{children}</p>;
}

/** What a drop on this column would propose for the card being dragged: « Déposer : proposer « Mettre dans le prochain sprint » ». */
function DropNote({ to, byId, t }: { to: CardColumn; byId: ReadonlyMap<string, FeatureItem>; t: Dictionary }) {
  const board = useBoard();
  const c = t.plan.cards;
  const active = board.activeId === null ? undefined : board.board.items.find((i) => i.id === board.activeId);
  const item = active && byId.get(active.id);
  if (!active || !item) return null;
  const change = dropChange(item, active.column as CardColumn, to);
  if (!change) return null;
  const words =
    change.sprint === "in" || change.sprint === "out"
      ? t.plan.pin.actions[change.sprint]
      : change.moscow === "wont"
        ? c.dropWont
        : change.moscow
          ? c.dropCeiling(t.plan.category[change.moscow])
          : null;
  return words ? <>{c.dropNote(words)}</> : null;
}

/** « Réserve bugs · 20 % par sprint », in the next one « 11 S1 à traiter maintenant », and « Voir les bugs ». */
function ReserveBand({ share, s1, onSeeBugs, t }: { share: string; s1: number; onSeeBugs: () => void; t: Dictionary }) {
  const c = t.plan.cards;
  return (
    <div className="flex flex-col gap-0.5 rounded-md border border-bad-line/60 bg-bad-subtle/60 px-2.5 py-1.5 text-xs">
      <div className="flex items-start gap-1.5">
        <Bug aria-hidden className="mt-px size-3.5 shrink-0 text-bad" />
        <span className="min-w-0 font-medium">{c.reserve(share)}</span>
        <button
          type="button"
          onClick={onSeeBugs}
          className="ml-auto shrink-0 rounded font-medium outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring/50"
        >
          {c.seeBugs}
        </button>
      </div>
      {s1 > 0 && <span className="font-mono text-[11px] font-semibold text-bad tabular-nums">{c.s1Now(s1)}</span>}
    </div>
  );
}

/** Under 1 024 px the columns scroll sideways: a round chevron on the right edge brings the next one in. */
function NextColumn({ root, t }: { root: RefObject<HTMLDivElement | null>; t: Dictionary }) {
  const scroll = () => {
    const board = root.current?.querySelector<HTMLElement>("[data-slot='board']");
    const column = board?.querySelector<HTMLElement>("[data-slot='board-column']");
    board?.scrollBy({ left: (column?.offsetWidth ?? 272) + 12, behavior: "smooth" });
  };
  return (
    <button
      type="button"
      onClick={scroll}
      aria-label={t.plan.cards.nextColumn}
      title={t.plan.cards.nextColumn}
      className="absolute top-1/2 right-1 z-10 flex h-18 w-8 -translate-y-1/2 items-center justify-center rounded-full border bg-background/95 text-muted-foreground shadow-sm outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
    >
      <ChevronRight aria-hidden className="size-4" />
    </button>
  );
}

/**
 * The bugs view in cards (spec § 5, recommendation a): columns S1 · S2 · S3, each in code's order, then « Sortis de la
 * voie » folded. On the kit board for its columns' look; no card drags here (the severity is the PO's call in the
 * request panel, not a drop).
 */
export function BugCards({ bugs, out, t }: { bugs: readonly BugItem[]; out: readonly BugItem[]; t: Dictionary }) {
  const sheet = useFeedbackSheet();
  const folds = usePlanFolds();
  const [measure, width] = useWidth<HTMLDivElement>();
  const openId = sheet?.view?.kind === "request" ? sheet.view.id : null;
  const columns = bugCardColumns(bugs);
  const outFolded = folds.folded("bugs_out");
  const scrolling = width !== null && width < CARDS_SCROLL;
  const share = columnWidth(width, outFolded ? 3 : 4);
  const size = scrolling ? "comfortable" : cardSize("next", share);
  const words = useStaticWords(t);
  const card = (bug: BugItem) => (
    <li key={bug.request_id} className="list-none">
      <BugCard
        bug={bug}
        size={size}
        open={openId === bug.request_id}
        onOpen={() => sheet?.open({ kind: "request", id: bug.request_id })}
        t={t}
      />
    </li>
  );
  const width3 = scrolling ? "w-68 snap-start" : "w-auto min-w-0 flex-1 basis-0";
  const outName = t.plan.bugsOut;
  return (
    <div ref={measure} className="h-full min-h-0">
      <Board columns={BUG_BOARD} items={NO_ITEMS} words={words} onDrop={() => undefined} overlay={() => null} className={cn(BOARD, scrolling && SCROLLING)}>
        {BUG_CARD_COLUMNS.map((severity) => (
          <BoardColumn
            key={severity}
            id={severity}
            scroll
            className={width3}
            head={<ColumnHead title={<span className={severity === "S1" ? "text-bad" : undefined}>{severity}</span>} count={columns[severity].length} />}
            note={<ColumnNote>{t.plan.cards.bugNotes[severity]}</ColumnNote>}
          >
            {columns[severity].length === 0 && severity === "S1" && bugs.length === 0 ? (
              <li className="list-none px-1 text-xs text-muted-foreground">{t.plan.bugsEmpty}</li>
            ) : (
              columns[severity].map(card)
            )}
          </BoardColumn>
        ))}
        {out.length > 0 && (
          <BoardColumn
            id="out"
            scroll
            folded={outFolded}
            className={width3}
            head={
              <ColumnHead
                title={outName}
                count={outFolded ? t.plan.groupCount(out.length) : out.length}
                fold={{
                  folded: outFolded,
                  label: outFolded ? t.plan.cards.unfold(outName) : t.plan.cards.fold(outName),
                  onToggle: () => folds.toggle("bugs_out"),
                }}
              />
            }
            note={outFolded ? undefined : <ColumnNote>{t.plan.bugsOutHint}</ColumnNote>}
          >
            {out.map(card)}
          </BoardColumn>
        )}
      </Board>
    </div>
  );
}

const BUG_BOARD: BoardColumnModel<DropRefusal>[] = [...BUG_CARD_COLUMNS.map((id) => ({ id })), { id: "out" }];
const NO_ITEMS: BoardItemModel[] = [];

/** The bugs board drags nothing; the kit still asks for its words. */
function useStaticWords(t: Dictionary): BoardWords<DropRefusal> {
  const b = t.plan.cards.board;
  return useMemo(
    () => ({
      roleDescription: b.roleDescription,
      instructions: b.instructions,
      itemName: (item) => item.id,
      columnName: (column) => column.id,
      refusal: () => t.plan.cards.rankIsCode,
      pickedUp: (at) => b.pickedUp(at.item, at.position, at.total, at.column),
      overPosition: (at) => b.overPosition(at.item, at.position, at.total, at.column),
      overColumn: (item, column) => b.overColumn(item, column),
      overRefused: (item, column, refusal) => b.overRefused(item, column, refusal),
      moved: (item, _from, to) => b.moved(item, to),
      reordered: (at) => b.overPosition(at.item, at.position, at.total, at.column),
      refused: (item, refusal) => b.refused(item, refusal),
      cancelled: (at) => b.cancelled(at.item, at.position, at.total, at.column),
    }),
    [b, t],
  );
}

/** Loading, in cards: skeletons in the board's shape, three heads and their cards. */
export function PlanCardsLoading() {
  return (
    <div aria-hidden className="flex h-full min-h-0 gap-3 overflow-hidden p-3">
      {CARD_COLUMNS.map((column) => (
        <div key={column} className="flex min-w-60 flex-1 basis-0 flex-col gap-2 rounded-lg bg-muted/60 p-2">
          <div className="flex flex-col gap-2 px-1 pt-1 pb-1">
            <Skeleton className="h-3 w-2/5" />
            <Skeleton className="h-1 w-full" />
          </div>
          {[0, 1, 2].map((i) => (
            <div key={i} className="flex flex-col gap-2 rounded-lg border bg-background p-3">
              <div className="flex justify-between">
                <Skeleton className="h-2.5 w-1/4" />
                <Skeleton className="h-2.5 w-10" />
              </div>
              <Skeleton className={cn("h-3", i % 2 ? "w-3/5" : "w-4/5")} />
              <Skeleton className="h-2.5 w-3/4" />
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
