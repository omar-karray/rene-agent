"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { ExternalLink, Inbox, MailPlus, SquareKanban } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { TwoPanes, useTwoPaneWorkspace } from "@/components/workspace/two-panes";
import { flux, NO_FILTERS, type BacklogItem, type FeedFilters, type FeedItem } from "@/lib/flux";
import { rowOf } from "@/lib/flux-inbox";
import { isRunning, othersBusy } from "@/lib/sample";
import { useFeedbackSheet, usePanelPage, type PanelPage } from "../_components/feedback-sheet";
import { PageHeader } from "../_components/text";
import { BacklogColumn } from "./backlog-column";
import { FeedColumn } from "./feed-column";
import { SampleDialog } from "./sample-dialog";
import { useSampleFlow } from "./sample-flow";
import { FLUX_WORKSPACE, type PaneId } from "./workspace";
import { InfoChip } from "@/components/kit/info-chip";

/*
 * Flux (T7.6): « ce que disent les clients → ce qui est dans le backlog », on one screen. Left, every feedback
 * (GET /feed); right, the Plane backlog, read-only (GET /backlog). The two sides answer each other:
 * - a feedback chosen on the left opens in the side panel, over the backlog column (`?feedback=`, the same view as on
 *   every page, with Flux's own backlog links: « CAD-185 » there closes the panel and shows the item); its row stays
 *   selected and lights the work items it leads to on the right (the first scrolled into view; on a folded backlog,
 *   its rail counts them), so closing the panel shows where it led;
 * - a work item chosen on the right keeps only the feedback behind it on the left, under a dismissible chip (a
 *   folded feed unfolds to show the result).
 * Esc closes the panel, then clears the checked rows, then the chosen feedback, then the work-item filter.
 *
 * The feed is the PO's inbox (design-2/flux/spec.md, owner's picks 2026-12-12): each row's « ouvert » mark (the panel
 * marks a feedback seen when it opens it), René's state on his line, quick views and the « Filtres » menu, a keyboard
 * cursor (j/k, o, u, x, a, /, ?) and the selection bar (feed-column.tsx).
 *
 * « Recevoir un retour client » (ADR-109), always in the header: one fictional customer feedback to test with, written
 * by the generator agent or by the tester, reviewed in a centred modal (sample-dialog.tsx), which then follows it to
 * its channel and its read, and to the analysis run when « Lancer l'analyse » was chosen: the page behind never
 * changes, and nothing is sent to the assistant's chat. Once found, the new row is on top of the feed.
 *
 * The header is every page's (`PageHeader`, TU.10), with the two tools behind the page as quiet links on its right. No
 * count tiles: each pane's header already counts its side, and the workspace keeps the viewport's height.
 *
 * Layout (the shared two-pane workspace, `components/workspace/two-panes.tsx`; globals.css, « Flux workspace »):
 * - ≥ 1100 px, a two-pane workspace that fills the viewport: the document never scrolls, each pane does. A divider
 *   sets the split (default 7/5); either pane folds to a rail (`[` and `]`). The split persists per browser, the fold
 *   only for the visit: « Retours » is open on every arrival (workspace.ts).
 * - 768–1099 px, the same full-height frame with one pane at a time under tabs.
 * - < 768 px (phones), tabs too, but the page scrolls as usual: one scroll for the thumb, the browser's bars can
 *   collapse, and the pane header sticks under the top bar.
 */

export type ScrollRequest = { id: string; n: number };

const FEED_ID = "flux-feed";
const BACKLOG_ID = "flux-backlog";
const SHORTCUTS: Record<string, PaneId> = { "[": "feed", "]": "backlog" };
/** Below these widths a pane stops being readable: the divider stops there. */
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

/**
 * The feed's current row of a feedback, from the very query the feed column reads (`["feed", filters]`, the same
 * cache entry): a refetch after a step or a change updates the panel's state line with the row. Null once the row has
 * left the filtered list: the panel then derives its state from its own detail (`feedbackState`), never a stale copy.
 */
function useFeedRow(filters: FeedFilters, id: number | null): FeedItem | null {
  const feed = useInfiniteQuery({
    queryKey: ["feed", filters],
    queryFn: ({ pageParam }) => flux.feed(filters, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
    enabled: id !== null,
  });
  return rowOf([feed.data?.pages], id);
}

export function FluxScreen() {
  const t = useT();
  useAppView();
  const root = useRef<HTMLDivElement>(null);
  const [filters, setFilters] = useState<FeedFilters>(NO_FILTERS);
  // The feedback last chosen, by id only: its row is read live from the feed's query (`rowOf`), never copied.
  const [selected, setSelected] = useState<number | null>(null);
  // The rows checked in the feed (its selection bar); a new filter starts a new selection.
  const [checked, setChecked] = useState<Set<number>>(() => new Set());
  const [checkedFor, setCheckedFor] = useState(filters);
  if (checkedFor !== filters) {
    setCheckedFor(filters);
    if (checked.size > 0) setChecked(new Set());
  }
  const sheet = useFeedbackSheet();
  // The row of the feedback the panel shows (back and forward included), else the last one opened (the panel closed).
  const shownId = sheet?.view?.kind === "feedback" ? sheet.view.id : null;
  const selectedId = shownId ?? selected;
  const current = useFeedRow(filters, selectedId);
  const [tab, setTab] = useState<PaneId>("feed");
  const [scroll, setScroll] = useState<ScrollRequest | null>(null);
  const workspace = useTwoPaneWorkspace(FLUX_WORKSPACE);
  const revealPane = workspace.reveal;

  const highlighted = useMemo(() => new Set(current?.backlog_refs.map((r) => r.id) ?? []), [current]);

  const scrollTo = useCallback((id: string) => setScroll((s) => ({ id, n: (s?.n ?? 0) + 1 })), []);

  const openFeedback = useCallback(
    (item: FeedItem, need?: number) => {
      setSelected(item.id);
      const first = item.backlog_refs[0];
      if (first) scrollTo(first.id);
      sheet?.open({ kind: "feedback", id: item.id, ...(need === undefined ? {} : { focus: { need } }) });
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

  const sample = useSampleFlow();

  const showInBacklog = useCallback(
    (id: string) => {
      setTab("backlog");
      revealPane("backlog");
      scrollTo(id);
    },
    [scrollTo, revealPane],
  );

  // The panel shows the feed's own backlog links for the feedback opened from its row (comments and Intake tickets
  // included); « Voir dans le backlog » there closes the panel and shows the item. Its row's state (partial, out,
  // another person's session) leads René's line in the panel too.
  const panelPage = useMemo<PanelPage>(
    () => ({
      feedbackBacklog: (id) => (current?.id === id ? { refs: current.backlog_refs, onShow: showInBacklog } : undefined),
      feedbackStatus: (id) => (current?.id === id ? { status: current.status, claimedBy: current.claimed_by } : undefined),
    }),
    [current, showInBacklog],
  );
  usePanelPage(panelPage);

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
    if (checked.size > 0) setChecked(new Set());
    else if (selected) setSelected(null);
    else if (filters.backlogItem) setFilters((f) => ({ ...f, backlogItem: null }));
    else return;
    event.preventDefault();
  }

  return (
    <div ref={root} className="flex flex-col gap-6 md:min-h-0 md:flex-1" onKeyDown={onKeyDown}>
      <PageHeader
        title={t.screens.flux.title}
        subtitle={t.screens.flux.subtitle}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              title={othersBusy(sample.view) ? t.flux.sample.othersBusy : t.flux.sample.receiveHint}
              disabled={othersBusy(sample.view) || isRunning(sample.view?.step) || sample.starting}
              onClick={sample.openModal}
            >
              <MailPlus className="text-gen" aria-hidden />
              {t.flux.sample.receive}
            </Button>
            <ToolButtons />
          </div>
        }
      />
      <TwoPanes
        workspace={workspace}
        tab={tab}
        onTab={setTab}
        tabsLabel={t.flux.tabs.label}
        resizeLabel={t.common.panes.resize}
        resizeHint={t.common.panes.resizeHint}
        shortcuts={SHORTCUTS}
        className="md:min-h-0 md:flex-1 md:overflow-hidden"
        slots={[
          {
            pane: "feed",
            id: FEED_ID,
            tab: t.flux.tabs.feed,
            minPx: MIN_FEED_PX,
            render: (fold) => (
              <FeedColumn
                id={FEED_ID}
                filters={filters}
                onFilters={setFilters}
                selectedId={selectedId}
                panelOpen={shownId !== null}
                onSelect={openFeedback}
                checked={checked}
                onChecked={setChecked}
                {...fold}
              />
            ),
          },
          {
            pane: "backlog",
            id: BACKLOG_ID,
            tab: (
              <>
                {t.flux.tabs.backlog}
                {highlighted.size > 0 && (
                  <InfoChip className="h-auto px-1.5 font-mono text-[11px] leading-4 tabular-nums">
                    {highlighted.size}
                    <span className="sr-only"> {t.flux.workspace.linked(highlighted.size)}</span>
                  </InfoChip>
                )}
              </>
            ),
            minPx: MIN_BACKLOG_PX,
            render: (fold) => (
              <BacklogColumn
                id={BACKLOG_ID}
                activeId={filters.backlogItem?.id ?? null}
                highlighted={highlighted}
                scroll={scroll}
                onSelect={selectBacklogItem}
                {...fold}
              />
            ),
          },
        ]}
      />
      <SampleDialog flow={sample} />
    </div>
  );
}

/**
 * « Ouvrir Mailpit » and « Ouvrir Plane »: the customers' inbox and the backlog, each in a new tab, at the URLs the API
 * holds (`GET /system/links`); a tool without one (production may run without Mailpit) shows no button.
 */
function ToolButtons() {
  const t = useT();
  const tools = useQuery({ queryKey: ["system-links"], queryFn: flux.toolLinks, staleTime: Infinity });
  const d = t.flux.tools;
  const links = [
    { id: "mailpit", url: tools.data?.mailpit, label: d.mailpit, hint: d.mailpitHint, Icon: Inbox },
    { id: "plane", url: tools.data?.plane, label: d.plane, hint: d.planeHint, Icon: SquareKanban },
  ].filter((link) => link.url);
  if (links.length === 0) return null;
  return (
    <nav aria-label={d.label} className="flex flex-wrap items-center gap-2">
      {links.map(({ id, url, label, hint, Icon }) => (
        <Button key={id} asChild variant="outline" size="sm" className="text-muted-foreground hover:text-foreground">
          <a href={url ?? undefined} target="_blank" rel="noreferrer" title={hint}>
            <Icon aria-hidden />
            {label}
            <ExternalLink className="size-3 opacity-60" aria-hidden />
          </a>
        </Button>
      ))}
    </nav>
  );
}
