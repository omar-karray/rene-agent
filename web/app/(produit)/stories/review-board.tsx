"use client";

import { useMemo, type Ref } from "react";
import { useT } from "@/components/locale";
import { Skeleton } from "@/components/ui/skeleton";
import { BOARD_COLUMNS, boardColumns, itemKey, reviewState, type FilterFacets, type ReviewFilters, type ReviewItem, type StoryLayout } from "@/lib/stories";
import { cn } from "@/lib/utils";
import { phaseClass, useLiveList, useLiveRow } from "../_components/live/live-text";
import { ReviewMark } from "../_components/review-parts";
import { Num } from "../_components/text";
import { AppliedFilters, FiltersButton, SearchBox } from "./review-filters";
import { Ago, ItemLine, ItemTitle, liveKeyOf, StoryLayoutMenu, type ListState } from "./review-list";
import type { RowPhase } from "@/lib/live-changes";

/*
 * B « Tableau par état » (design-2/stories/spec.md item 1, board 2 right): one column per state (À valider, À renvoyer,
 * Envoyées dans Plane, Rejetées), the cards in each newest first; a card opens the item in the side sheet over the
 * board (stories-screen.tsx), the same pane as A's. The search, « Filtres » and the layout switch are A's; the views
 * are the columns themselves. A live change plays on the cards as on A's rows (a story drafted or restored fades in,
 * its title typed; a deleted one fades out; an edited one flashes).
 */
export function ReviewBoard({
  state,
  items,
  filters,
  onFilters,
  facets,
  selected,
  onSelect,
  layout,
  onLayout,
  now,
  searchRef,
}: {
  state: ListState;
  items: ReviewItem[];
  filters: ReviewFilters;
  onFilters: (change: (filters: ReviewFilters) => ReviewFilters) => void;
  facets: FilterFacets | undefined;
  selected: string | null;
  onSelect: (item: ReviewItem) => void;
  layout: StoryLayout;
  onLayout: (layout: StoryLayout) => void;
  now: Date;
  searchRef: Ref<HTMLInputElement>;
}) {
  const t = useT();
  const s = t.stories;
  const columns = useMemo(() => boardColumns(items), [items]);
  return (
    <section aria-label={s.layout.names.board} className="@container/list flex min-h-0 flex-1 flex-col rounded-xl border bg-background">
      <div className="flex flex-col gap-2 border-b px-4 py-3">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-medium">{s.list.title}</h2>
          <Num className="text-xs text-muted-foreground">{state.kind === "loading" ? "–" : items.length}</Num>
          <div className="ml-auto">
            <StoryLayoutMenu layout={layout} onLayout={onLayout} />
          </div>
        </div>
        <div className="flex max-w-xl items-center gap-2">
          <SearchBox q={filters.q} onFilters={onFilters} inputRef={searchRef} />
          <FiltersButton filters={filters} onFilters={onFilters} facets={facets} />
        </div>
        <AppliedFilters filters={filters} onFilters={onFilters} />
      </div>
      {state.kind === "error" ? (
        <div role="alert" className="m-4 rounded-md border border-warn-line bg-warn-subtle px-3 py-2.5 text-sm text-warn">
          {s.error.list}
        </div>
      ) : (
        <div className="scroll-thin grid min-h-0 flex-1 auto-cols-[minmax(14rem,1fr)] grid-flow-col gap-3 overflow-auto p-3">
          {BOARD_COLUMNS.map((column) => (
            <section key={column} aria-label={s.columns[column]} className="flex min-h-0 flex-col gap-2 rounded-lg bg-muted/40 p-2">
              <h3 className="flex items-center gap-1.5 px-1 pt-1 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">
                {s.columns[column]}
                <span className="font-mono tabular-nums">{state.kind === "loading" ? "–" : columns[column].length}</span>
              </h3>
              {state.kind === "loading" ? (
                <ul className="flex flex-col gap-2">
                  {[0, 1].map((i) => (
                    <Skeleton key={i} className="h-24 w-full rounded-lg" />
                  ))}
                </ul>
              ) : (
                <BoardCards items={columns[column]} selected={selected} onSelect={onSelect} now={now} />
              )}
            </section>
          ))}
        </div>
      )}
    </section>
  );
}

/** A column's cards, following live changes: a card comes in fading, goes fading out at its place. */
function BoardCards({
  items,
  selected,
  onSelect,
  now,
}: {
  items: readonly ReviewItem[];
  selected: string | null;
  onSelect: (item: ReviewItem) => void;
  now: Date;
}) {
  const cards = useLiveList(items, liveKeyOf);
  return (
    <ul className="flex flex-col gap-2">
      {cards.map(({ key, item, phase }) => (
        <BoardCard key={key} item={item} open={selected === itemKey(item)} onOpen={() => onSelect(item)} now={now} phase={phase} />
      ))}
    </ul>
  );
}

function BoardCard({ item, open, onOpen, now, phase }: { item: ReviewItem; open: boolean; onOpen: () => void; now: Date; phase: RowPhase }) {
  const t = useT();
  const changed = useLiveRow(item.kind === "story" ? liveKeyOf(item) : null);
  return (
    <li className={cn("rounded-lg", changed, phaseClass(phase))}>
      <button
        type="button"
        aria-current={open || undefined}
        onClick={onOpen}
        className={cn(
          "flex w-full flex-col gap-1.5 rounded-lg border bg-background p-3 text-left transition-colors outline-none hover:border-foreground/20 focus-visible:ring-2 focus-visible:ring-ring/50",
          open && "border-foreground/40",
        )}
      >
        <span className="flex items-center gap-2">
          <ReviewMark state={reviewState(item)} />
          {item.row.drafted_at && (
            <span className="ml-auto text-muted-foreground">
              <Ago at={item.row.drafted_at} now={now} />
            </span>
          )}
        </span>
        <span lang="fr" className="line-clamp-3 text-sm leading-5 font-medium">
          <ItemTitle item={item} />
        </span>
        <ItemLine item={item} t={t} facts="first" />
      </button>
    </li>
  );
}
