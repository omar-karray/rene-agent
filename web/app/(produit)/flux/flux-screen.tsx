"use client";

import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
} from "react";
import { useT } from "@/components/locale";
import { SplitDivider } from "@/components/workspace/split-divider";
import { NO_FILTERS, type BacklogItem, type FeedFilters, type FeedItem } from "@/lib/flux";
import { useMediaQuery } from "@/lib/layout-store";
import { cn } from "@/lib/utils";
import { useFeedbackSheet, usePanelPage, type PanelPage } from "../_components/feedback-sheet";
import { BacklogColumn } from "./backlog-column";
import { FeedColumn } from "./feed-column";
import { SPLIT, useWorkspaceLayout, WIDE_QUERY, type PaneId } from "./workspace";

/*
 * Flux (T7.6): « ce que disent les clients → ce qui est dans le backlog », on one screen. Left, every feedback
 * (GET /feed); right, the Plane backlog, read-only (GET /backlog). The two sides answer each other:
 * - a feedback chosen on the left opens in the side panel, over the backlog column (`?feedback=`, the same view as on
 *   every page, with Flux's own backlog links: « CAD-185 » there closes the panel and shows the item); its row stays
 *   selected and lights the work items it leads to on the right (the first scrolled into view; on a folded backlog,
 *   its rail counts them), so closing the panel shows where it led;
 * - a work item chosen on the right keeps only the feedback behind it on the left, under a dismissible chip (a
 *   folded feed unfolds to show the result).
 * Esc closes the panel, then clears the chosen feedback, then the work-item filter.
 *
 * Layout (globals.css, « Flux workspace »):
 * - ≥ 1100 px, a two-pane workspace that fills the viewport: the document never scrolls, each pane does. A divider
 *   sets the split (default 7/5); either pane folds to a rail (`[` and `]`). Split and fold persist per browser.
 * - 768–1099 px, the same full-height frame with one pane at a time under tabs.
 * - < 768 px (phones), tabs too, but the page scrolls as usual: one scroll for the thumb, the browser's bars can
 *   collapse, and the pane header sticks under the top bar.
 */

type Tab = "feed" | "backlog";
export type ScrollRequest = { id: string; n: number };

const FEED_ID = "flux-feed";
const BACKLOG_ID = "flux-backlog";
const SHORTCUTS: Record<string, PaneId> = { "[": "feed", "]": "backlog" };
const RAIL = "2.75rem";
/** Below these widths a pane stops being readable: the divider stops there (CSS min-widths back it up). */
const MIN_FEED_PX = 400;
const MIN_BACKLOG_PX = 340;

/**
 * Marks <html> while Flux is on screen, so globals.css can make the shell an app view (no page scroll). Not
 * `html:has(.flux-workspace)`: with `cacheComponents`, Next keeps a left page mounted but hidden (React Activity),
 * so its DOM stays and the page lock would outlive the visit. Activity does run effect cleanups when it hides a
 * page, so the mark is removed on leaving and put back on return. A layout effect, so it lands before paint.
 */
function useAppView() {
  useLayoutEffect(() => {
    const html = document.documentElement;
    html.classList.add("flux-view");
    return () => html.classList.remove("flux-view");
  }, []);
}

export function FluxScreen() {
  const t = useT();
  useAppView();
  const root = useRef<HTMLDivElement>(null);
  const frame = useRef<HTMLDivElement>(null);
  const [filters, setFilters] = useState<FeedFilters>(NO_FILTERS);
  const [selected, setSelected] = useState<FeedItem | null>(null);
  const sheet = useFeedbackSheet();
  // The row of the feedback the panel shows (back and forward included), else the last one opened (the panel closed).
  const shownId = sheet?.view?.kind === "feedback" ? sheet.view.id : null;
  const selectedId = shownId ?? selected?.id ?? null;
  const current = selected?.id === selectedId ? selected : null;
  const [tab, setTab] = useState<Tab>("feed");
  const [scroll, setScroll] = useState<ScrollRequest | null>(null);

  const wide = useMediaQuery(WIDE_QUERY, true);
  const { layout, setSplit, toggle, reveal } = useWorkspaceLayout();
  const [preview, setPreview] = useState<number | null>(null); // the split while dragging, stored on release
  // Width changes animate only once the PO acts: the stored layout lands on first paint without a slide.
  const [animated, setAnimated] = useState(false);
  const collapsed = wide ? layout.collapsed : null;
  const split = preview ?? layout.split;

  const highlighted = useMemo(() => new Set(current?.backlog_refs.map((r) => r.id) ?? []), [current]);

  const scrollTo = useCallback((id: string) => setScroll((s) => ({ id, n: (s?.n ?? 0) + 1 })), []);

  const togglePane = useCallback(
    (pane: PaneId) => {
      setAnimated(true);
      toggle(pane);
    },
    [toggle],
  );

  const revealPane = useCallback(
    (pane: PaneId) => {
      setAnimated(true);
      reveal(pane);
    },
    [reveal],
  );

  const openFeedback = useCallback(
    (item: FeedItem) => {
      setSelected(item);
      const first = item.backlog_refs[0];
      if (first) scrollTo(first.id);
      sheet?.open({ kind: "feedback", id: item.id });
    },
    [scrollTo, sheet],
  );

  const selectBacklogItem = useCallback(
    (item: BacklogItem) => {
      setSelected(null);
      setFilters((f) => ({ ...f, backlogItem: f.backlogItem?.id === item.id ? null : { id: item.id, ref: item.ref } }));
      setTab("feed"); // narrow screens: show the result of the filter
      revealPane("feed"); // a folded feed unfolds for the same reason
    },
    [revealPane],
  );

  const showInBacklog = useCallback(
    (id: string) => {
      setTab("backlog");
      revealPane("backlog");
      scrollTo(id);
    },
    [scrollTo, revealPane],
  );

  // The panel shows the feed's own backlog links for the feedback opened from its row (comments and Intake tickets
  // included); « Voir dans le backlog » there closes the panel and shows the item.
  const panelPage = useMemo<PanelPage>(
    () => ({
      feedbackBacklog: (id) => (current?.id === id ? { refs: current.backlog_refs, onShow: showInBacklog } : undefined),
    }),
    [current, showInBacklog],
  );
  usePanelPage(panelPage);

  // `[` folds or unfolds the feed, `]` the backlog: wide screens only, never while typing or with a modifier.
  useEffect(() => {
    if (!wide) return;
    function onKey(event: globalThis.KeyboardEvent) {
      const pane = SHORTCUTS[event.key];
      if (!pane || event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey || isTyping(event.target)) return;
      event.preventDefault();
      togglePane(pane);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [wide, togglePane]);

  // Phones scroll the page: the pane headers stick right under the shell's top bar, whose height varies (wraps).
  useEffect(() => {
    const el = root.current;
    const bar = el?.closest(".product-shell")?.querySelector<HTMLElement>(":scope > header");
    if (!el || !bar) return;
    const observer = new ResizeObserver(() => el.style.setProperty("--pane-top", `${bar.offsetHeight}px`));
    observer.observe(bar);
    return () => observer.disconnect();
  }, []);

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    // Portaled popovers (a select's list) bubble through React but are not inside the screen: theirs to handle.
    if (event.key !== "Escape" || !root.current?.contains(event.target as Node)) return;
    if (selected) setSelected(null);
    else if (filters.backlogItem) setFilters((f) => ({ ...f, backlogItem: null }));
    else return;
    event.preventDefault();
  }

  const feedWidth =
    collapsed === "feed" ? RAIL : collapsed === "backlog" ? `calc(100% - ${RAIL} - 1px)` : `calc((100% - 1px) * ${split})`;
  const transition = animated && preview === null && "transition-[width] duration-200 ease-out motion-reduce:transition-none";

  return (
    <div ref={root} className="flex flex-col gap-4 md:min-h-0 md:flex-1" onKeyDown={onKeyDown}>
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div className="flex min-w-0 flex-col gap-0.5">
          <h1 className="text-xl font-semibold tracking-tight">{t.screens.flux.title}</h1>
          <p className="max-w-4xl text-sm text-muted-foreground">{t.screens.flux.subtitle}</p>
        </div>
        <div
          role="tablist"
          aria-label={t.flux.tabs.label}
          className="inline-flex shrink-0 rounded-lg border bg-muted/60 p-0.5 min-[1100px]:hidden"
        >
          {(["feed", "backlog"] as const).map((id) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={tab === id}
              aria-controls={id === "feed" ? FEED_ID : BACKLOG_ID}
              onClick={() => setTab(id)}
              className={cn(
                "inline-flex h-7 items-center gap-1.5 rounded-md px-3 text-sm font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
                tab === id ? "bg-background text-foreground shadow-xs" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {t.flux.tabs[id]}
              {id === "backlog" && highlighted.size > 0 && (
                <span className="rounded-full bg-foreground px-1.5 font-mono text-[11px] leading-4 text-background tabular-nums">
                  {highlighted.size}
                  <span className="sr-only"> {t.flux.workspace.linked(highlighted.size)}</span>
                </span>
              )}
            </button>
          ))}
        </div>
      </div>
      <div
        ref={frame}
        className={cn(
          "flux-workspace flex flex-col rounded-xl border bg-background",
          "md:min-h-0 md:flex-1 md:overflow-hidden min-[1100px]:flex-row",
        )}
      >
        <div
          style={{ "--feed-w": feedWidth } as CSSProperties}
          className={cn(
            "min-w-0 md:min-h-0 md:max-[1099px]:flex-1 min-[1100px]:w-(--feed-w)",
            collapsed === null && "min-[1100px]:min-w-[25rem]",
            tab !== "feed" && "max-[1099px]:hidden",
            transition,
          )}
        >
          <FeedColumn
            id={FEED_ID}
            filters={filters}
            onFilters={setFilters}
            selectedId={selectedId}
            onSelect={openFeedback}
            collapsible={wide}
            collapsed={collapsed === "feed"}
            onToggle={() => togglePane("feed")}
          />
        </div>
        <SplitDivider
          orientation="vertical"
          frame={frame}
          controls={FEED_ID}
          split={split}
          limits={SPLIT}
          minFirstPx={MIN_FEED_PX}
          minSecondPx={MIN_BACKLOG_PX}
          onPreview={setPreview}
          onCommit={setSplit}
          disabled={collapsed !== null}
          label={t.flux.workspace.resize}
          hint={t.flux.workspace.resizeHint}
          className="hidden min-[1100px]:block"
        />
        <div
          className={cn(
            "min-w-0 md:min-h-0 md:flex-1",
            collapsed === null && "min-[1100px]:min-w-[20rem]",
            tab !== "backlog" && "max-[1099px]:hidden",
          )}
        >
          <BacklogColumn
            id={BACKLOG_ID}
            activeId={filters.backlogItem?.id ?? null}
            highlighted={highlighted}
            scroll={scroll}
            onSelect={selectBacklogItem}
            collapsible={wide}
            collapsed={collapsed === "backlog"}
            onToggle={() => togglePane("backlog")}
          />
        </div>
      </div>
    </div>
  );
}

function isTyping(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return (
    target.isContentEditable ||
    ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) ||
    target.closest('[role="combobox"], [role="listbox"], [role="menu"]') !== null
  );
}
