"use client";

import { type Ref } from "react";
import { useT } from "@/components/locale";
import { Skeleton } from "@/components/ui/skeleton";
import { BOARD_COLUMNS, boardColumns, itemKey, reviewState, type FilterFacets, type ReviewFilters, type ReviewItem, type StoryLayout } from "@/lib/stories";
import { cn } from "@/lib/utils";
import { ReviewMark } from "../_components/review-parts";
import { Num } from "../_components/text";
import { AppliedFilters, FiltersButton, SearchBox } from "./review-filters";
import { Ago, ItemLine, StoryLayoutMenu, type ListState } from "./review-list";

/*
 * B « Tableau par état » (design-2/stories/spec.md item 1, board 2 right): one column per state (À valider, À renvoyer,
 * Envoyées dans Plane, Rejetées), the cards in each newest first; a card opens the item in the side sheet over the
 * board (stories-screen.tsx), the same pane as A's. The search, « Filtres » and the layout switch are A's; the views
 * are the columns themselves.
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
  const columns = boardColumns(items);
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
              <ul className="flex flex-col gap-2">
                {state.kind === "loading"
                  ? [0, 1].map((i) => <Skeleton key={i} className="h-24 w-full rounded-lg" />)
                  : columns[column].map((item) => (
                      <li key={itemKey(item)}>
                        <button
                          type="button"
                          aria-current={selected === itemKey(item) || undefined}
                          onClick={() => onSelect(item)}
                          className={cn(
                            "flex w-full flex-col gap-1.5 rounded-lg border bg-background p-3 text-left transition-colors outline-none hover:border-foreground/20 focus-visible:ring-2 focus-visible:ring-ring/50",
                            selected === itemKey(item) && "border-foreground/40",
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
                            {item.row.title}
                          </span>
                          <ItemLine item={item} t={t} facts="first" />
                        </button>
                      </li>
                    ))}
              </ul>
            </section>
          ))}
        </div>
      )}
    </section>
  );
}
