"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, ArrowUpRight, GripVertical, Maximize2, Minimize2, Minus } from "lucide-react";
import { panelStore, setPanelPrefs, useIsAdmin } from "@/components/activity-panel/store";
import { currentViewport, track } from "@/components/float-window/pointer";
import { ResizeHandles } from "@/components/float-window/resize-handles";
import { usePillDrag } from "@/components/float-window/use-pill-drag";
import { useViewport } from "@/components/float-window/use-viewport";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  countLabel,
  FILTER_LABELS,
  filterItems,
  foldForSheet,
  mergeFeed,
  newestId,
  openedFromStrip,
  PANEL_FILTERS,
  PANEL_MIN_SIZE,
  PANEL_WORDS as W,
  panelLayout,
  STRIP_FALLBACK,
  stripPos,
  unseenCount,
  type PanelFilter,
  type PanelItem,
  type PanelPrefs,
} from "@/lib/activity-panel";
import { api as appApi } from "@/lib/api";
import { arrowStep, clampPos, resizeRect, type Edges, type Rect, type Size } from "@/lib/float-window";
import { HEARD_EN } from "@/lib/i18n/heard-en";
import { cn } from "@/lib/utils";
import { ActivityRow } from "@/app/console/activity/activity-feed";
import { api } from "@/app/console/_lib/api";
import { QueryError } from "@/app/console/_components/status";
import { useFeedbackSheet } from "../feedback-sheet";
import { useActivityStream } from "./use-activity-stream";

/*
 * The developer's activity window (owner, 2026-12-12): René's sibling, for an admin who turned it on from the account
 * menu. It floats bottom right (René keeps the left), folds to a strip that counts what came since it was last open,
 * moves, resizes and enlarges as René's window does (the shared pieces: `lib/float-window.ts`,
 * `components/float-window/`), and folds whenever the feedback panel opens: never over it. It shows the console's feed
 * (`GET /console/activity`, the Activity page's line) with the stream's events on top as they come, René's heard line
 * under the event it tells. English only, like the console (ADR-025). Nothing of it renders for anyone else.
 */

const FEED_KEY = ["activity-panel"] as const;
const FEED_LIMIT = 100;
const NO_FILTERS = { username: null, type: null, since: null, until: null };

/** The window, for an admin who turned it on; nothing at all otherwise (no stream opened, no feed read). */
export function ActivityPanel() {
  const admin = useIsAdmin();
  const prefs = panelStore.useLayout();
  if (!admin || !prefs.enabled) return null;
  return <ActivityWindow prefs={prefs} />;
}

function ActivityWindow({ prefs }: { prefs: PanelPrefs }) {
  const queryClient = useQueryClient();
  const me = useQuery({ queryKey: ["me"], queryFn: appApi.me, staleTime: Infinity });
  const username = me.data?.username ?? "";
  const sheetOpen = useFeedbackSheet()?.shown ?? false;
  const view = useViewport();
  const where = panelLayout(prefs, view, sheetOpen);
  const [filter, setFilter] = useState<PanelFilter>("all");
  const [dragging, setDragging] = useState(false);
  const [stripSize, setStripSize] = useState<Size>(STRIP_FALLBACK);
  const strip = useRef<HTMLButtonElement>(null);
  const windowRef = useRef<HTMLElement>(null);
  const focusNext = useRef<"window" | "strip" | null>(null);

  const feed = useQuery({ queryKey: FEED_KEY, queryFn: () => api.activity(NO_FILTERS, null, FEED_LIMIT) });
  const refetch = useCallback(() => void queryClient.invalidateQueries({ queryKey: FEED_KEY }), [queryClient]);
  const { live, connected } = useActivityStream(refetch);
  const items = useMemo(() => mergeFeed(feed.data?.events ?? [], live, username), [feed.data, live, username]);
  const newest = newestId(items);
  const unseen = unseenCount(items, prefs.seenId);
  const arrived = useMemo(() => new Set(live.map((l) => (l.kind === "notice" ? l.notice.id : l.heard.id))), [live]);

  // Never over the feedback panel: its opening folds the window, and the fold is kept (`foldForSheet`).
  useEffect(() => {
    const folded = foldForSheet(prefs, sheetOpen);
    if (folded !== prefs) setPanelPrefs({ mode: folded.mode });
  }, [prefs, sheetOpen]);

  // Open, the window has seen everything; a first look starts the count from the newest event.
  useEffect(() => {
    if (newest === null) return;
    if (prefs.seenId === null || (where.kind === "window" && newest > prefs.seenId)) setPanelPrefs({ seenId: newest });
  }, [newest, prefs.seenId, where.kind]);

  // Focus follows the person's own moves: the window when opened, the strip when folded.
  useEffect(() => {
    const wanted = focusNext.current;
    if (wanted === null) return;
    if ((wanted === "window") !== (where.kind === "window")) return;
    focusNext.current = null;
    (wanted === "window" ? windowRef : strip).current?.focus();
  }, [where.kind]);

  useLayoutEffect(() => {
    const el = strip.current;
    if (!el) return;
    const observer = new ResizeObserver(() => setStripSize({ width: el.offsetWidth, height: el.offsetHeight }));
    observer.observe(el);
    return () => observer.disconnect();
  }, [where.kind]);

  const fold = () => {
    focusNext.current = "strip";
    setPanelPrefs({ mode: "strip" });
  };
  const open = () => {
    focusNext.current = "window";
    const rect = strip.current?.getBoundingClientRect();
    const current = panelStore.read();
    setPanelPrefs(rect ? openedFromStrip(current, rect, currentViewport()) : { mode: "open" });
  };
  const stripAt = stripPos(prefs.strip, stripSize, view, sheetOpen);
  const drag = usePillDrag({
    moveTo: (to, transient) => setPanelPrefs({ strip: stripPos(to, stripSize, view, sheetOpen) }, { transient }),
    commit: () => setPanelPrefs({}),
    onOpen: open,
  });

  /** The window's position, stored for the size it has now (normal or large). */
  const placeAt = (rect: Rect, transient: boolean) =>
    setPanelPrefs(prefs.expanded ? { largePos: { x: rect.x, y: rect.y } } : { pos: { x: rect.x, y: rect.y } }, { transient });

  function startMove(e: PointerEvent<HTMLElement>) {
    if (where.kind !== "window" || e.button !== 0) return;
    e.preventDefault();
    const start: Rect = where;
    setDragging(true);
    track(
      e,
      (dx, dy) => placeAt({ ...start, ...clampPos({ x: start.x + dx, y: start.y + dy }, start, currentViewport()) }, true),
      () => {
        setPanelPrefs({});
        setDragging(false);
      },
    );
  }

  function startResize(e: PointerEvent<HTMLElement>, edges: Edges) {
    if (where.kind !== "window" || e.button !== 0) return;
    e.preventDefault();
    const start: Rect = where;
    setDragging(true);
    // A resized large window becomes a normal one at that size and place.
    track(
      e,
      (dx, dy) => {
        const r = resizeRect(start, edges, dx, dy, currentViewport(), PANEL_MIN_SIZE);
        setPanelPrefs({ expanded: false, size: { width: r.width, height: r.height }, pos: { x: r.x, y: r.y } }, { transient: true });
      },
      () => {
        setPanelPrefs({});
        setDragging(false);
      },
    );
  }

  function moveByKey(e: KeyboardEvent<HTMLElement>) {
    const step = arrowStep(e);
    if (where.kind !== "window" || !step) return;
    e.preventDefault();
    placeAt({ ...where, ...clampPos({ x: where.x + step[0], y: where.y + step[1] }, where, currentViewport()) }, false);
  }

  function resizeByKey(e: KeyboardEvent<HTMLElement>) {
    const step = arrowStep(e);
    if (where.kind !== "window" || !step) return;
    e.preventDefault();
    const r = resizeRect(where, { e: true, s: true }, step[0], step[1], currentViewport(), PANEL_MIN_SIZE);
    setPanelPrefs({ expanded: false, size: { width: r.width, height: r.height }, pos: { x: r.x, y: r.y } });
  }

  if (where.kind === "strip") {
    const count = unseen > 0 ? countLabel(unseen) : null;
    return (
      <button
        ref={strip}
        type="button"
        lang="en"
        data-activity-strip
        {...drag.handlers}
        aria-expanded={false}
        aria-controls="activity-window"
        aria-label={[W.open, unseen > 0 && W.unseen(unseen)].filter(Boolean).join(" · ")}
        title={unseen > 0 ? W.unseen(unseen) : W.open}
        style={{ left: stripAt.x, top: stripAt.y }}
        className={cn(
          "fixed z-[60] inline-flex h-10 touch-none items-center gap-2 rounded-full border bg-background pr-3 pl-3.5 text-sm font-medium select-none",
          "shadow-[0_6px_20px_-8px_rgb(0_0_0/0.25)] outline-none hover:border-foreground/25 dark:shadow-[0_8px_24px_-8px_rgb(0_0_0/0.8)]",
          "focus-visible:ring-3 focus-visible:ring-ring/50",
          drag.dragging ? "cursor-grabbing" : "transition-[box-shadow,transform] hover:-translate-y-px motion-reduce:transition-none motion-reduce:hover:translate-y-0",
        )}
      >
        <LiveDot connected={connected} />
        <span>{W.title}</span>
        {count && (
          <span className="min-w-5 rounded-full bg-foreground px-1.5 py-px text-center font-mono text-[11px] leading-4 tabular-nums text-background">
            {count}
          </span>
        )}
      </button>
    );
  }

  const shown = filterItems(items, filter, username);
  const stripCentre = `${stripAt.x + stripSize.width / 2 - where.x}px ${stripAt.y + stripSize.height / 2 - where.y}px`;
  return (
    <section
      ref={windowRef}
      id="activity-window"
      lang="en"
      tabIndex={-1}
      aria-label={W.title}
      onKeyDown={(e) => {
        if (e.key !== "Escape") return;
        e.preventDefault();
        fold();
      }}
      style={{ left: where.x, top: where.y, width: where.width, height: where.height, transformOrigin: stripCentre }}
      className={cn(
        "chat-pop-in fixed z-[60] flex flex-col overflow-hidden rounded-2xl border bg-background outline-none",
        "shadow-[0_12px_40px_-12px_rgb(0_0_0/0.25),0_2px_6px_rgb(0_0_0/0.06)] dark:shadow-[0_16px_48px_-12px_rgb(0_0_0/0.8),0_2px_6px_rgb(0_0_0/0.4)]",
        dragging ? "select-none" : "transition-[width,height,left,top] duration-200 ease-out motion-reduce:transition-none",
      )}
    >
      <header
        // the header is the window's grip: a drag anywhere on it but its buttons and links moves the window
        onPointerDown={(e) => !(e.target as HTMLElement).closest("button, a") && startMove(e)}
        className="flex cursor-grab items-center gap-2 border-b py-2 pr-2 pl-1.5 active:cursor-grabbing"
      >
        <button
          type="button"
          aria-label={W.move}
          title={W.move}
          onPointerDown={startMove}
          onKeyDown={moveByKey}
          className="flex h-7 w-5 cursor-grab items-center justify-center rounded text-muted-foreground/70 outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring active:cursor-grabbing"
        >
          <GripVertical className="size-4" aria-hidden />
        </button>
        <Activity className="size-4 text-muted-foreground" aria-hidden />
        <h2 className="text-sm font-semibold">{W.title}</h2>
        <span className="flex items-center gap-1.5 font-mono text-[11px] text-muted-foreground">
          <LiveDot connected={connected} />
          {connected ? W.live : W.offline}
        </span>
        <div className="ml-auto flex shrink-0 items-center">
          <Button variant="ghost" size="icon-sm" asChild>
            <Link href="/console/activity" aria-label={W.console} title={W.console}>
              <ArrowUpRight aria-hidden />
            </Link>
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={() => setPanelPrefs({ expanded: !prefs.expanded })}
            aria-pressed={prefs.expanded}
            aria-label={prefs.expanded ? W.restore : W.expand}
            title={prefs.expanded ? W.restore : W.expand}
          >
            {prefs.expanded ? <Minimize2 aria-hidden /> : <Maximize2 aria-hidden />}
          </Button>
          <Button variant="ghost" size="icon-sm" onClick={fold} aria-label={W.fold} title={W.fold}>
            <Minus aria-hidden />
          </Button>
        </div>
      </header>
      <FilterRow value={filter} onChange={setFilter} />
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
        {feed.error ? (
          <div className="p-3">
            <QueryError error={feed.error} />
          </div>
        ) : feed.isPending ? (
          <div className="space-y-2 p-3">
            {[0, 1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-12" />
            ))}
          </div>
        ) : shown.length === 0 ? (
          <p className="p-4 text-sm text-muted-foreground">{items.length === 0 ? W.empty : W.emptyFiltered}</p>
        ) : (
          <ul className="divide-y">
            {shown.map((item) => (
              <Line key={item.event.id} item={item} arrived={arrived.has(item.event.id)} />
            ))}
          </ul>
        )}
      </div>
      <ResizeHandles label={W.resize} onResize={startResize} onKey={resizeByKey} ring="focus-visible:ring-ring" />
    </section>
  );
}

/** One event: the console's line, stacked; René's heard line below the event it tells; a hairline when it came live. */
function Line({ item, arrived }: { item: PanelItem; arrived: boolean }) {
  return (
    <ActivityRow
      event={item.event}
      stacked
      className={cn("border-l-2 border-l-transparent", arrived && "border-l-foreground/35 bg-muted/30")}
    >
      {item.heard && (
        <p className="flex gap-1.5 pt-0.5 text-xs leading-relaxed">
          <span className="shrink-0 font-mono text-muted-foreground">{W.heard}</span>
          <span className="text-foreground/85">{HEARD_EN.line(item.heard)}</span>
        </p>
      )}
    </ActivityRow>
  );
}

function FilterRow({ value, onChange }: { value: PanelFilter; onChange: (filter: PanelFilter) => void }) {
  return (
    <div role="group" aria-label={W.filters} className="flex items-center gap-1 border-b px-2 py-1.5">
      {PANEL_FILTERS.map((f) => (
        <button
          key={f}
          type="button"
          aria-pressed={value === f}
          onClick={() => onChange(f)}
          className={cn(
            "rounded-md px-2 py-0.5 text-xs outline-none transition-colors focus-visible:ring-2 focus-visible:ring-ring",
            value === f ? "bg-muted font-medium text-foreground" : "text-muted-foreground hover:bg-muted/60 hover:text-foreground",
          )}
        >
          {FILTER_LABELS[f]}
        </button>
      ))}
    </div>
  );
}

/** The stream's state: a green dot while it is open, a grey ring once it closed. */
function LiveDot({ connected }: { connected: boolean }) {
  return (
    <span
      aria-hidden
      className={cn("size-2 shrink-0 rounded-full", connected ? "bg-ok-dot" : "border border-muted-foreground/60")}
    />
  );
}
