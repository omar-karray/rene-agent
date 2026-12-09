"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { ExternalLink, Inbox, MailPlus, Sparkles, SquareKanban } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { TwoPanes, useTwoPaneWorkspace } from "@/components/workspace/two-panes";
import { api } from "@/lib/api";
import { flux, NO_FILTERS, type BacklogItem, type FeedFilters, type FeedItem } from "@/lib/flux";
import { GUIDED_KEY } from "@/lib/guided";
import { headerAction, inPane, isRunning, othersBusy } from "@/lib/sample";
import { useFeedbackSheet, usePanelPage, type PanelPage } from "../_components/feedback-sheet";
import { PageHeader } from "../_components/text";
import { BacklogColumn } from "./backlog-column";
import { FeedColumn } from "./feed-column";
import { GuidedPanel } from "./guided-panel";
import { SampleDialog } from "./sample-dialog";
import { useSampleFlow } from "./sample-flow";
import { SamplePane } from "./sample-pane";
import { FLUX_WORKSPACE, type PaneId } from "./workspace";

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
 * « Recevoir un retour client » (ADR-109) asks René for one fictional customer feedback: the PO reviews it in a modal
 * (sample-dialog.tsx), it travels to its channel and is read while the right pane follows it (sample-pane.tsx), then the
 * guided analysis opens there, started on it (guided-panel.tsx): the feed stays beside it, the new row on top, and a
 * feedback key the panel shows opens in the side panel like a row of the feed. Closing the panel brings the backlog
 * back; the session waits on the server. While it waits, the header's button reads « Reprendre l'analyse » and opens
 * it: a new session cannot start then, so a new feedback would not be read first (`lib/sample.ts`, `headerAction`).
 *
 * The header is every page's (`PageHeader`, TU.10), with the two tools behind the page as quiet links on its right. No
 * count tiles: each pane's header already counts its side, and the workspace keeps the viewport's height.
 *
 * Layout (the shared two-pane workspace, `components/workspace/two-panes.tsx`; globals.css, « Flux workspace »):
 * - ≥ 1100 px, a two-pane workspace that fills the viewport: the document never scrolls, each pane does. A divider
 *   sets the split (default 7/5); either pane folds to a rail (`[` and `]`). Split and fold persist per browser.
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

export function FluxScreen() {
  const t = useT();
  useAppView();
  const root = useRef<HTMLDivElement>(null);
  const [filters, setFilters] = useState<FeedFilters>(NO_FILTERS);
  const [selected, setSelected] = useState<FeedItem | null>(null);
  const sheet = useFeedbackSheet();
  // The row of the feedback the panel shows (back and forward included), else the last one opened (the panel closed).
  const shownId = sheet?.view?.kind === "feedback" ? sheet.view.id : null;
  const selectedId = shownId ?? selected?.id ?? null;
  const current = selected?.id === selectedId ? selected : null;
  const [tab, setTab] = useState<PaneId>("feed");
  const [scroll, setScroll] = useState<ScrollRequest | null>(null);
  const [right, setRight] = useState<"backlog" | "guided" | "sample">("backlog");
  const [startOn, setStartOn] = useState<number | null>(null);
  const workspace = useTwoPaneWorkspace(FLUX_WORKSPACE);
  const revealPane = workspace.reveal;

  const clearStart = useCallback(() => setStartOn(null), []);

  const highlighted = useMemo(() => new Set(current?.backlog_refs.map((r) => r.id) ?? []), [current]);

  const scrollTo = useCallback((id: string) => setScroll((s) => ({ id, n: (s?.n ?? 0) + 1 })), []);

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

  const showRight = useCallback(
    (pane: "guided" | "sample") => {
      setRight(pane);
      setTab("backlog"); // narrow screens: the right column is where it shows
      revealPane("backlog");
    },
    [revealPane],
  );
  const sample = useSampleFlow({
    onDelivering: () => showRight("sample"),
    onFound: (feedbackId) => {
      setStartOn(feedbackId);
      showRight("guided");
    },
  });
  const session = useQuery({ queryKey: GUIDED_KEY, queryFn: api.guided });
  const guided = right === "guided";
  // The pane follows the flow while it is on its way (or failed there); otherwise the backlog is back.
  const following = right === "sample" && sample.view !== undefined && (inPane(sample.view) || sample.view.step === "done");

  const showInBacklog = useCallback(
    (id: string) => {
      setRight("backlog"); // the backlog comes back to show the item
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

  return (
    <div ref={root} className="flex flex-col gap-6 md:min-h-0 md:flex-1" onKeyDown={onKeyDown}>
      <PageHeader
        title={t.screens.flux.title}
        subtitle={t.screens.flux.subtitle}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {headerAction(session.data) === "resume" ? (
              <Button
                variant="outline"
                size="sm"
                title={t.flux.sample.resumeHint}
                aria-pressed={guided}
                onClick={guided ? () => setRight("backlog") : () => showRight("guided")}
              >
                <Sparkles className="text-ai" aria-hidden />
                {t.flux.sample.resume}
              </Button>
            ) : (
              <Button
                variant="outline"
                size="sm"
                title={othersBusy(sample.view) ? t.flux.sample.othersBusy : t.flux.sample.receiveHint}
                disabled={othersBusy(sample.view) || isRunning(sample.view?.step) || sample.starting}
                onClick={sample.receive}
              >
                <MailPlus className="text-ai" aria-hidden />
                {t.flux.sample.receive}
              </Button>
            )}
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
                onSelect={openFeedback}
                {...fold}
              />
            ),
          },
          {
            pane: "backlog",
            id: BACKLOG_ID,
            tab: (
              <>
                {guided ? t.flux.guided.title : following ? t.flux.sample.paneTitle : t.flux.tabs.backlog}
                {!guided && !following && highlighted.size > 0 && (
                  <span className="rounded-full bg-foreground px-1.5 font-mono text-[11px] leading-4 text-background tabular-nums">
                    {highlighted.size}
                    <span className="sr-only"> {t.flux.workspace.linked(highlighted.size)}</span>
                  </span>
                )}
              </>
            ),
            minPx: MIN_BACKLOG_PX,
            render: (fold) =>
              guided ? (
                <GuidedPanel
                  id={BACKLOG_ID}
                  onClose={() => setRight("backlog")}
                  startOn={startOn}
                  onStarted={clearStart}
                  {...fold}
                />
              ) : following ? (
                <SamplePane
                  id={BACKLOG_ID}
                  flow={sample}
                  onClose={() => {
                    sample.dismiss();
                    setRight("backlog");
                  }}
                  {...fold}
                />
              ) : (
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
