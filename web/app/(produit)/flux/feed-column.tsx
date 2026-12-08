"use client";

import { useEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { MessagesSquare, Search, X } from "lucide-react";
import { useT } from "@/components/locale";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { flux, NO_FILTERS, PERIODS, type FeedFilters, type FeedItem, type Period } from "@/lib/flux";
import { CHANNELS, FEEDBACK_KINDS, type FeedbackKind } from "@/lib/product";
import { cn } from "@/lib/utils";
import { ErrorNote } from "../_components/error-note";
import { ChannelIcon } from "./channel-icon";
import { FeedRow } from "./feed-row";
import { Pane } from "@/components/workspace/pane";
import { useMediaQuery } from "@/lib/layout-store";
import { FRAMED_QUERY } from "./workspace";

const SEARCH_DELAY_MS = 300;
const ALL = "all";

type Props = {
  id: string;
  filters: FeedFilters;
  onFilters: Dispatch<SetStateAction<FeedFilters>>;
  selectedId: number | null;
  /** A row clicked: Flux opens it in the side panel and keeps it selected. */
  onSelect: (item: FeedItem) => void;
  collapsible: boolean;
  collapsed: boolean;
  onToggle: () => void;
};

/** The left pane: every feedback, newest first, loaded a page at a time as the PO scrolls. */
export function FeedColumn({
  id,
  filters,
  onFilters,
  selectedId,
  onSelect,
  collapsible,
  collapsed,
  onToggle,
}: Props) {
  const t = useT();
  const f = t.flux.feed;
  const scroller = useRef<HTMLDivElement>(null);
  const sentinel = useRef<HTMLDivElement>(null);
  // From 768 px the pane scrolls itself; on a phone the page does, and the viewport is the observer's root.
  const framed = useMediaQuery(FRAMED_QUERY, true);
  const feed = useInfiniteQuery({
    queryKey: ["feed", filters],
    queryFn: ({ pageParam }) => flux.feed(filters, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
  });
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = feed;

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

  const items = feed.data?.pages.flatMap((p) => p.items) ?? [];
  const nextPageError = feed.isFetchNextPageError ? feed.error : null; // the pages shown stay
  const first = feed.data?.pages[0];
  const total = first?.total ?? null;
  const narrowed = narrowedBy(filters);

  return (
    <Pane
      id={id}
      label={f.label}
      title={t.flux.tabs.feed}
      icon={MessagesSquare}
      side="left"
      count={feed.isPending ? null : (total ?? 0)}
      countLabel={total === null ? null : f.total(total)}
      meta={
        filters.backlogItem && (
          <span className="inline-flex h-6 min-w-0 items-center gap-1 rounded-full border border-foreground/30 bg-muted/60 pr-0.5 pl-2 text-xs">
            <span className="truncate">{f.behind(filters.backlogItem.ref)}</span>
            <button
              type="button"
              aria-label={f.clearBehind(filters.backlogItem.ref)}
              title={f.clearBehind(filters.backlogItem.ref)}
              onClick={() => onFilters((c) => ({ ...c, backlogItem: null }))}
              className="rounded-full p-0.5 text-muted-foreground outline-none hover:bg-background hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
            >
              <X aria-hidden className="size-3" />
            </button>
          </span>
        )
      }
      toolbar={<FilterBar filters={filters} onFilters={onFilters} />}
      collapsible={collapsible}
      collapsed={collapsed}
      onToggle={onToggle}
      labels={t.flux.workspace}
      shortcut="["
      scrollerRef={scroller}
    >
      {first?.backlog === "unavailable" && (
        <p className="border-b bg-muted/40 px-4 py-2 text-xs text-muted-foreground">{f.planePartial}</p>
      )}
      {feed.isPending ? (
        <FeedSkeleton />
      ) : feed.isError ? (
        <div className="p-4">
          <ErrorNote error={feed.error} />
        </div>
      ) : items.length === 0 ? (
        <div className="m-4 flex flex-col items-start gap-2 rounded-xl border border-dashed p-5 text-sm text-muted-foreground">
          <p>
            {filters.backlogItem && !narrowed
              ? f.emptyBehind(filters.backlogItem.ref)
              : narrowed || filters.backlogItem
                ? f.emptyFiltered
                : f.empty}
          </p>
          {(narrowed || filters.backlogItem) && (
            <button
              type="button"
              className="text-foreground underline-offset-4 hover:underline"
              onClick={() => onFilters(NO_FILTERS)}
            >
              {f.clearFilters}
            </button>
          )}
        </div>
      ) : (
        // Bottom padding: the floating assistant (bottom left) never hides the last item.
        <div className="pb-24">
          <ul className="divide-y">
            {items.map((item) => (
              <FeedRow
                key={item.id}
                item={item}
                selected={item.id === selectedId}
                onOpen={() => onSelect(item)}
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
      )}
    </Pane>
  );
}

// ── Filter bar ──────────────────────────────────────────────────────────────────────────────────────

function FilterBar({
  filters,
  onFilters,
}: {
  filters: FeedFilters;
  onFilters: Dispatch<SetStateAction<FeedFilters>>;
}) {
  const t = useT();
  const f = t.flux.feed;
  const [q, setQ] = useState(filters.q);
  const [shownQ, setShownQ] = useState(filters.q);
  // The filters were reset from outside (« Effacer les filtres »): the box follows (React's derived-state pattern).
  if (filters.q !== shownQ) {
    setShownQ(filters.q);
    setQ(filters.q);
  }

  useEffect(() => {
    const timer = setTimeout(() => onFilters((current) => (current.q === q ? current : { ...current, q })), SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [q, onFilters]);

  const toggleChannel = (channel: (typeof CHANNELS)[number]) =>
    onFilters((current) => ({
      ...current,
      channels: current.channels.includes(channel)
        ? current.channels.filter((c) => c !== channel)
        : [...current.channels, channel],
    }));

  return (
    <div className="flex flex-col gap-2 px-4 pb-3">
      <div className="flex flex-wrap items-center gap-2">
        <label className="relative min-w-44 flex-1">
          <span className="sr-only">{f.search}</span>
          <Search aria-hidden className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
          <Input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={f.searchPlaceholder}
            className="h-8 pl-8"
          />
        </label>
        <Select
          value={filters.days ? String(filters.days) : ALL}
          onValueChange={(v) => onFilters((c) => ({ ...c, days: v === ALL ? null : (Number(v) as Period) }))}
        >
          <SelectTrigger size="sm" aria-label={f.period}>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>{f.allTime}</SelectItem>
            {PERIODS.map((days) => (
              <SelectItem key={days} value={String(days)}>
                {f.lastDays(days)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select
          value={filters.kind ?? ALL}
          onValueChange={(v) => onFilters((c) => ({ ...c, kind: v === ALL ? null : (v as FeedbackKind) }))}
        >
          <SelectTrigger size="sm" aria-label={f.kind}>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>{f.allKinds}</SelectItem>
            {FEEDBACK_KINDS.map((kind) => (
              <SelectItem key={kind} value={kind}>
                {t.feedback.kinds[kind]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      <div role="group" aria-label={f.channels} className="flex flex-wrap items-center gap-1.5 text-xs">
        {CHANNELS.map((channel) => {
          const on = filters.channels.includes(channel);
          return (
            <button
              key={channel}
              type="button"
              aria-pressed={on}
              onClick={() => toggleChannel(channel)}
              className={cn(
                "inline-flex h-6 items-center gap-1 rounded-full border px-2 transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
                on ? "border-foreground bg-foreground text-background" : "text-muted-foreground hover:bg-muted/60 hover:text-foreground",
              )}
            >
              <ChannelIcon channel={channel} className="size-3" />
              {t.common.channels[channel]}
            </button>
          );
        })}
      </div>
    </div>
  );
}

/** Placeholder rows shaped like the real ones (same paddings and line boxes): nothing jumps when data lands. */
function FeedSkeleton() {
  return (
    <ul className="divide-y" aria-busy>
      {Array.from({ length: 7 }, (_, i) => (
        <li key={i} className="flex flex-col gap-1.5 border-l-2 border-l-transparent py-3 pr-4 pl-3.5">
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

/** Whether the search, a channel, a kind or a period narrows the feed (the work-item filter is apart). */
function narrowedBy(filters: FeedFilters): boolean {
  return Boolean(filters.q.trim() || filters.channels.length || filters.kind || filters.days);
}
