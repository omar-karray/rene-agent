"use client";

import { useEffect, useMemo, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { keepPreviousData, useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { MessagesSquare, X } from "lucide-react";
import { useT } from "@/components/locale";
import { Skeleton } from "@/components/ui/skeleton";
import { analysisRuns } from "@/lib/analysis-run";
import { countsKey, flux, type FeedFilters, type FeedItem } from "@/lib/flux";
import {
  clearFilters,
  extendSelection,
  isNarrowed,
  isReadingNow,
  moveCursor,
  rowMark,
  selectionState,
  toAnalyse,
  toggleChecked,
} from "@/lib/flux-inbox";
import { analyseCommand, GUIDED_READING_KEY } from "@/lib/guided";
import { formatKey } from "@/lib/keys";
import type { WorkRow } from "@/lib/live-work";
import { cn } from "@/lib/utils";
import { Pane } from "@/components/workspace/pane";
import { useMediaQuery } from "@/lib/layout-store";
import { useChat } from "../_components/chat/chat-context";
import { ErrorNote } from "../_components/error-note";
import { useRefetchOnWork } from "../_components/live/live-work";
import { useMarkSeen } from "../_components/use-seen";
import { FeedRow } from "./feed-row";
import { AppliedFilters, FiltersButton, SearchBox, ViewBar } from "./inbox-filters";
import { InboxLayoutMenu, useInboxPrefs } from "./inbox-layout";
import { SelectionBar } from "./selection-bar";
import { KeyHints, ShortcutsSheet } from "./shortcuts-sheet";
import { useFeedKeys } from "./use-feed-keys";
import { ViewPick, ViewRail } from "./view-rail";
import { FRAMED_QUERY } from "./workspace";

/*
 * The left pane, Flux as the PO's inbox (design-2/flux/spec.md, the owner's picks of 2026-12-12): every feedback, newest
 * first, loaded a page at a time as the PO scrolls. Its filters are the view bar (F1, the default) or the rail of views
 * (F2), the PO's pick in the pane header with the density; the counts come from `GET /feed/counts`. The keyboard moves a
 * cursor and checks rows; while a row is checked the selection bar replaces the toolbar. A row opened in the panel is
 * marked seen by the panel itself.
 */

type Props = {
  id: string;
  filters: FeedFilters;
  onFilters: Dispatch<SetStateAction<FeedFilters>>;
  /** The row whose feedback the panel shows (or showed last). */
  selectedId: number | null;
  /** The panel shows a feedback now: the cursor's moves open theirs too. */
  panelOpen: boolean;
  /** A row opened: Flux opens it in the side panel and keeps it selected; `need`: on that need's card (a need chip
   * clicked, by its position). */
  onSelect: (item: FeedItem, need?: number) => void;
  checked: ReadonlySet<number>;
  onChecked: (checked: Set<number>) => void;
  collapsible: boolean;
  collapsed: boolean;
  onToggle: () => void;
};

export function FeedColumn({
  id,
  filters,
  onFilters,
  selectedId,
  panelOpen,
  onSelect,
  checked,
  onChecked,
  collapsible,
  collapsed,
  onToggle,
}: Props) {
  const t = useT();
  const f = t.flux.feed;
  const queryClient = useQueryClient();
  const scroller = useRef<HTMLDivElement>(null);
  const sentinel = useRef<HTMLDivElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const [prefs, setPrefs] = useInboxPrefs();
  const [cursor, setCursor] = useState<number | null>(null);
  const [help, setHelp] = useState(false);
  const chat = useChat();
  const { mark, failed } = useMarkSeen();
  // From 768 px the pane scrolls itself; on a phone the page does, and the viewport is the observer's root.
  const framed = useMediaQuery(FRAMED_QUERY, true);
  const feed = useInfiniteQuery({
    queryKey: ["feed", filters],
    queryFn: ({ pageParam }) => flux.feed(filters, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
  });
  const counts = useQuery({
    queryKey: ["feed-counts", countsKey(filters)],
    queryFn: () => flux.counts(filters),
    placeholderData: keepPreviousData,
  });
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = feed;

  // René reads a feedback now (the chat's guided step, or a run while it is unread): its row shows the live mark, and
  // once he is done the feed and its counts are read again.
  // Never fetched: the chat writes the key (`setQueryData`); no initial data, so nothing reads a clock at prerender.
  const reading = useQuery<number | null>({ queryKey: GUIDED_READING_KEY, queryFn: () => null, enabled: false });
  const run = useQuery({ queryKey: ["analysis-run"], queryFn: analysisRuns.status });
  const readingId = reading.data ?? null;
  const running = run.data?.running === true;
  const active = readingId !== null || running;
  const [follow, setFollow] = useState({ active, ends: 0 }); // `ends`: how many readings ended while on screen
  if (follow.active !== active) setFollow({ active, ends: follow.ends + (follow.active ? 1 : 0) });
  useEffect(() => {
    if (follow.ends === 0) return;
    void queryClient.invalidateQueries({ queryKey: ["feed"] });
    void queryClient.invalidateQueries({ queryKey: ["feed-counts"] });
  }, [follow.ends, queryClient]);

  // A run's readings land row by row (R7): the feed and its counts are read again when a chunk's readings are saved
  // or a feedback's needs judged, so its line settles into today's state as the result's 30 s end.
  useRefetchOnWork(SETTLES_A_ROW, FEED_KEYS);

  // The next page loads when the end of the list comes into view inside the pane.
  useEffect(() => {
    const target = sentinel.current;
    if (!target || !hasNextPage) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting) && !isFetchingNextPage) void fetchNextPage();
      },
      { root: framed ? scroller.current : null, rootMargin: "400px 0px" },
    );
    observer.observe(target);
    return () => observer.disconnect();
  }, [hasNextPage, isFetchingNextPage, fetchNextPage, framed]);

  // New filters, a new list: it starts from its top.
  useEffect(() => {
    scroller.current?.scrollTo({ top: 0 });
  }, [filters]);

  const items = useMemo(() => feed.data?.pages.flatMap((p) => p.items) ?? [], [feed.data]);
  const ids = useMemo(() => items.map((i) => i.id), [items]);
  const byId = useMemo(() => new Map(items.map((i) => [i.id, i])), [items]);
  const nextPageError = feed.isFetchNextPageError ? feed.error : null; // the pages shown stay
  const first = feed.data?.pages[0];
  // The demo clock; an older API says nothing: when the page was fetched, on the browser's.
  const clock = first?.now ?? feed.dataUpdatedAt;
  const now = useMemo(() => new Date(clock), [clock]);
  const total = first?.total ?? null;
  const narrowed = isNarrowed(filters);
  const checkedItems = items.filter((i) => checked.has(i.id));
  const analysable = toAnalyse(checkedItems);

  // The cursor's row gets the focus and comes into view.
  const focusRow = (rowId: number) => {
    setCursor(rowId);
    const row = scroller.current?.querySelector<HTMLElement>(`[data-feed-row="${rowId}"]`);
    row?.focus({ preventScroll: true });
    row?.scrollIntoView({ block: "nearest" });
  };
  const targets = (): FeedItem[] => (checked.size > 0 ? checkedItems : cursor !== null && byId.has(cursor) ? [byId.get(cursor)!] : []);
  const sendToAnalysis = (rows: FeedItem[]) => {
    const keys = toAnalyse(rows).map((i) => formatKey("feedback", i));
    if (keys.length > 0) chat?.ask(analyseCommand(keys.join(" ")));
  };

  useFeedKeys(
    {
      move: (step, extend) => {
        if (extend) {
          const next = extendSelection(ids, checked, cursor, step);
          onChecked(next.checked);
          if (next.cursor !== null) focusRow(next.cursor);
          return;
        }
        const next = moveCursor(ids, cursor, step);
        if (next === null) return;
        focusRow(next);
        const item = byId.get(next);
        if (panelOpen && item) onSelect(item); // the panel follows the cursor, as a mail's reading pane
      },
      open: () => {
        const item = cursor !== null ? byId.get(cursor) : undefined;
        if (item) onSelect(item);
      },
      toggleRead: () => {
        const rows = targets();
        if (rows.length > 0) void mark(rows.map((r) => r.id), !rows.every((r) => r.seen));
      },
      markViewRead: () => void mark(items.filter((i) => !i.seen).map((i) => i.id), true),
      check: () => {
        if (cursor !== null) onChecked(toggleChecked(checked, cursor));
      },
      analyse: () => sendToAnalysis(targets()),
      search: () => search.current?.focus(),
      help: () => setHelp(true),
    },
    !collapsed,
  );

  const toolbarBody =
    checked.size > 0 ? (
      <SelectionBar
        count={checked.size}
        state={selectionState(ids, checked)}
        toAnalyse={analysable.length}
        busy={false}
        onAll={(all) => onChecked(all ? new Set(ids) : new Set())}
        onRead={(seen) => void mark([...checked], seen)}
        onAnalyse={() => sendToAnalysis(checkedItems)}
        onClear={() => onChecked(new Set())}
      />
    ) : (
      <>
        <div className="flex items-center gap-2">
          <SearchBox filters={filters} onFilters={onFilters} inputRef={search} />
          <FiltersButton filters={filters} onFilters={onFilters} counts={counts.data} />
        </div>
        <AppliedFilters filters={filters} onFilters={onFilters} />
      </>
    );
  const rail = prefs.layout === "rail";

  const list = feed.isPending ? (
    <FeedSkeleton />
  ) : feed.isError ? (
    <div className="p-4">
      <ErrorNote error={feed.error} />
    </div>
  ) : items.length === 0 ? (
    <EmptyFeed filters={filters} narrowed={narrowed} onFilters={onFilters} />
  ) : (
    // Bottom padding: the floating assistant (bottom left) never hides the last item.
    <div className="pb-24">
      <ul className="divide-y" aria-label={f.label}>
        {items.map((item) => (
          <FeedRow
            key={item.id}
            item={item}
            now={now}
            density={prefs.density}
            // René's own steps come from the work log (the row's line, `useReneOn`); here only the chat's guided read
            mark={rowMark(item, isReadingNow(item, readingId, false))}
            open={item.id === selectedId}
            cursor={item.id === cursor}
            checked={checked.has(item.id)}
            selecting={checked.size > 0}
            onOpen={(need) => {
              setCursor(item.id);
              onSelect(item, need);
            }}
            onCheck={(range) => {
              setCursor(item.id);
              onChecked(range && cursor !== null ? rangeChecked(ids, checked, cursor, item.id) : toggleChecked(checked, item.id));
            }}
          />
        ))}
      </ul>
      <div ref={sentinel} />
      <div className="flex flex-col items-center gap-2 border-t px-4 py-4 text-xs text-muted-foreground">
        {hasNextPage ? (
          <button
            type="button"
            disabled={isFetchingNextPage}
            onClick={() => void fetchNextPage()}
            className="underline-offset-4 hover:text-foreground hover:underline disabled:no-underline"
          >
            {isFetchingNextPage ? f.loadingMore : f.loadMore}
          </button>
        ) : (
          <span>{f.end}</span>
        )}
        {nextPageError && <ErrorNote error={nextPageError} />}
      </div>
    </div>
  );

  return (
    <div className="@container/feed h-full min-w-0">
      <Pane
        id={id}
        label={f.label}
        title={t.flux.tabs.feed}
        icon={MessagesSquare}
        side="left"
        count={feed.isPending ? null : (total ?? 0)}
        countLabel={total === null ? null : f.total(total)}
        meta={filters.backlogItem && <BehindChip filters={filters} onFilters={onFilters} />}
        actions={<InboxLayoutMenu prefs={prefs} onChange={setPrefs} />}
        toolbar={
          rail ? undefined : (
            <div className="flex flex-col gap-2 px-4 pb-3">
              {checked.size === 0 && <ViewBar filters={filters} onFilters={onFilters} counts={counts.data} />}
              {toolbarBody}
            </div>
          )
        }
        collapsible={collapsible}
        collapsed={collapsed}
        onToggle={onToggle}
        labels={t.common.panes}
        shortcut="["
        scrollerRef={scroller}
        footer={<KeyHints onHelp={() => setHelp(true)} />}
      >
        {first?.backlog === "unavailable" && (
          <p className="border-b bg-muted/40 px-4 py-2 text-xs text-muted-foreground">{f.planePartial}</p>
        )}
        {failed && <p className="border-b bg-muted/40 px-4 py-2 text-xs text-muted-foreground">{t.flux.inbox.markFailed}</p>}
        {rail ? (
          <div className="flex min-h-full">
            <div className="w-44 shrink-0 border-r @max-[37.5rem]/feed:hidden">
              <div className="sticky top-0">
                <ViewRail filters={filters} onFilters={onFilters} counts={counts.data} />
              </div>
            </div>
            <div className="min-w-0 flex-1">
              <div className="sticky top-0 z-[2] flex flex-col gap-2 border-b bg-background px-3 py-2.5">
                {checked.size === 0 && (
                  <div className="@min-[37.5rem]/feed:hidden">
                    <ViewPick filters={filters} onFilters={onFilters} counts={counts.data} />
                  </div>
                )}
                {toolbarBody}
              </div>
              {list}
            </div>
          </div>
        ) : (
          list
        )}
      </Pane>
      <ShortcutsSheet open={help} onOpenChange={setHelp} />
    </div>
  );
}

/** Shift+click on a box: every row between the cursor and this one checked. */
function rangeChecked(ids: readonly number[], checked: ReadonlySet<number>, from: number, to: number): Set<number> {
  const a = ids.indexOf(from);
  const b = ids.indexOf(to);
  if (a === -1 || b === -1) return toggleChecked(checked, to);
  const next = new Set(checked);
  for (const id of ids.slice(Math.min(a, b), Math.max(a, b) + 1)) next.add(id);
  return next;
}

function BehindChip({ filters, onFilters }: { filters: FeedFilters; onFilters: Dispatch<SetStateAction<FeedFilters>> }) {
  const t = useT();
  const f = t.flux.feed;
  if (!filters.backlogItem) return null;
  const ref = filters.backlogItem.ref;
  return (
    <span className="inline-flex h-6 min-w-0 items-center gap-1 rounded-full border border-foreground/30 bg-muted/60 pr-0.5 pl-2 text-xs">
      <span className="truncate">{f.behind(ref)}</span>
      <button
        type="button"
        aria-label={f.clearBehind(ref)}
        title={f.clearBehind(ref)}
        onClick={() => onFilters((c) => ({ ...c, backlogItem: null }))}
        className="rounded-full p-0.5 text-muted-foreground outline-none hover:bg-background hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
      >
        <X aria-hidden className="size-3" />
      </button>
    </span>
  );
}

/** No row: nothing read yet, nothing under the filters, nothing behind the work item, or everything read (« À lire »). */
function EmptyFeed({
  filters,
  narrowed,
  onFilters,
}: {
  filters: FeedFilters;
  narrowed: boolean;
  onFilters: Dispatch<SetStateAction<FeedFilters>>;
}) {
  const t = useT();
  const f = t.flux.feed;
  const i = t.flux.inbox;
  const allRead = filters.view === "to_read" && !narrowed && !filters.backlogItem;
  const text = allRead
    ? i.allRead
    : filters.backlogItem && !narrowed
      ? f.emptyBehind(filters.backlogItem.ref)
      : narrowed || filters.backlogItem || filters.view !== "all"
        ? f.emptyFiltered
        : f.empty;
  const action = allRead
    ? { label: i.seeAll, run: () => onFilters((c) => ({ ...c, view: "all" })) }
    : narrowed || filters.backlogItem
      ? { label: f.clearFilters, run: () => onFilters(clearFilters) }
      : null;
  return (
    <div className="m-4 flex flex-col items-start gap-2 rounded-xl border border-dashed p-5 text-sm text-muted-foreground">
      <p>{text}</p>
      {action && (
        <button type="button" className="text-foreground underline-offset-4 hover:underline" onClick={action.run}>
          {action.label}
        </button>
      )}
    </div>
  );
}

/** Placeholder rows shaped like the real ones (same paddings and line boxes): nothing jumps when data lands. */
function FeedSkeleton() {
  return (
    <ul className="divide-y" aria-busy>
      {Array.from({ length: 7 }, (_, i) => (
        <li key={i} className={cn("flex flex-col gap-1.5 border-l-2 border-l-transparent py-3 pr-4 pl-7")}>
          <span className="flex h-4 items-center gap-2">
            <Skeleton className="h-3 w-40" />
            <Skeleton className="ml-auto h-3 w-8" />
          </span>
          <span className="flex h-10 flex-col justify-center gap-2">
            <Skeleton className="h-3 w-full" />
            <Skeleton className="h-3 w-3/4" />
          </span>
          <span className="flex h-4 items-center">
            <Skeleton className="h-3 w-52" />
          </span>
        </li>
      ))}
    </ul>
  );
}
/** The work log's rows after which a row of the feed reads differently: a reading saved, a need judged. */
const SETTLES_A_ROW = (row: WorkRow) =>
  row.phase !== "start" && (row.step === "save_readings" || row.step === "judge_needs");
const FEED_KEYS = [["feed"], ["feed-counts"]] as const;

