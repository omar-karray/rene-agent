"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ReneMark } from "@/components/kit/rene-mark";
import { useT } from "@/components/locale";
import { Kbd } from "@/components/kit/kbd";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { TwoPanes, defineTwoPaneWorkspace, isTyping, useTwoPaneWorkspace } from "@/components/workspace/two-panes";
import { formatKey } from "@/lib/keys";
import { useBugSheets, useStories } from "@/lib/objects";
import {
  NO_REVIEW_FILTERS,
  applyFilters,
  filterFacets,
  itemKey,
  landingView,
  reviewItems,
  storyCommand,
  viewCounts,
  viewGroups,
  viewOf,
  type ListView,
  type ReviewFilters,
  type ReviewItem,
} from "@/lib/stories";
import { BugSheetPane } from "../_components/bug-sheet-pane";
import { useChat } from "../_components/chat/chat-context";
import { StoryWorkspaceById } from "../_components/story-workspace";
import { PageHeader } from "../_components/text";
import { OnUrlId } from "../_components/url-param";
import { BatchButton, RunStrip, useBatch } from "./batch-panel";
import { ReviewBoard } from "./review-board";
import { ReviewList, useStoryLayout, type ListState } from "./review-list";

/*
 * Stories, the PO's review desk (design-2/stories/spec.md, the owner's picks of 2026-12-12): where they reread what René
 * drafted, user stories and bug sheets in one list, correct the words if needed and decide, one item at a time, what
 * goes to Plane. Two layouts behind one switch, remembered per browser:
 * - A « Liste et lecture » (the default, board 7): Flux's workspace, the list on the left (5/12), the reading pane on
 *   the right; J / K move through the rows. Under 1100 px, one pane at a time under « Stories · Lecture » tabs.
 * - B « Tableau par état » (board 2): a column per state; the item opens in a side sheet over the board.
 * The header holds « Rédiger avec René » (René's Story skill, in the chat) and « Rédiger les 5 premières » (the batch,
 * its run strip over the list). From 768 px the page is an app view: only the panes scroll.
 *
 * Addresses: `?story=12` selects the story (René's card « Ouvrir dans l'éditeur », the side panel's links on this
 * page, a batch's report); `?draft=3`, a request's « Rédiger la story », puts `/story REQ-3` in René's composer and
 * sends nothing. Both are read once, then dropped from the address.
 */

type PaneId = "list" | "reading";

const STORIES_WORKSPACE = defineTwoPaneWorkspace<PaneId>(
  "po-copilot.stories-workspace.v1",
  ["list", "reading"],
  { min: 0.3, max: 0.6, initial: 5 / 12 },
  { persistFold: false },
);
const LIST_ID = "stories-list";
const READING_ID = "stories-reading";
const MIN_LIST_PX = 340;
const MIN_READING_PX = 460;

type Selected = { kind: ReviewItem["kind"]; id: number };
const keyOf = (s: Selected) => `${s.kind}:${s.id}`;

/** Marks <html> while Stories is on screen, so globals.css makes the shell an app view (as Flux's, flux-screen.tsx). */
function useAppView() {
  useLayoutEffect(() => {
    const html = document.documentElement;
    html.classList.add("app-view");
    return () => html.classList.remove("app-view");
  }, []);
}

export function StoriesScreen() {
  const t = useT();
  const s = t.stories;
  useAppView();
  const router = useRouter();
  const chat = useChat();
  const batch = useBatch();
  const [layout, setLayout] = useStoryLayout();
  const workspace = useTwoPaneWorkspace(STORIES_WORKSPACE);
  const search = useRef<HTMLInputElement>(null);

  const stories = useStories();
  const sheets = useBugSheets();
  const items = useMemo(
    () => (stories.data ? reviewItems(stories.data, sheets.data ?? []) : undefined),
    [stories.data, sheets.data],
  );
  const state: ListState = stories.isError
    ? { kind: "error", error: stories.error, onRetry: () => void stories.refetch() }
    : items === undefined || sheets.isPending
      ? { kind: "loading" }
      : { kind: "ready" };
  // The list's clock: when it was read (the rows' « 2 min » stay put between reads).
  const now = useMemo(() => new Date(stories.dataUpdatedAt), [stories.dataUpdatedAt]);

  const [view, setView] = useState<ListView | null>(null);
  const shownView: ListView = view ?? (items ? landingView(items) : "forYou");
  const [filters, setFilters] = useState<ReviewFilters>(NO_REVIEW_FILTERS);
  const onFilters = useCallback((change: (f: ReviewFilters) => ReviewFilters) => setFilters(change), []);
  const filtered = useMemo(() => (items ? applyFilters(items, filters) : []), [items, filters]);
  const groups = useMemo(() => viewGroups(filtered, shownView), [filtered, shownView]);
  const rows = useMemo(() => groups.flatMap((g) => g.items), [groups]);

  const [selected, setSelected] = useState<Selected | null>(null);
  const [tab, setTab] = useState<PaneId>("list");
  const [sheetOpen, setSheetOpen] = useState(false);
  // An item named by the address: once the list holds it, the view that shows it.
  const [reveal, setReveal] = useState<string | null>(null);
  if (reveal && items) {
    const item = items.find((i) => itemKey(i) === reveal);
    if (item && shownView !== "all" && viewOf(item) !== shownView) setView(viewOf(item));
    setReveal(null);
  }
  // A: the pane shows the row picked, else the first row of the view.
  const first = rows[0];
  const shown: Selected | null =
    selected ?? (layout === "list" && first ? { kind: first.kind, id: first.kind === "story" ? first.row.story_id : first.row.sheet_id } : null);
  const shownKey = shown ? keyOf(shown) : null;

  const select = useCallback(
    (item: ReviewItem) => {
      setSelected({ kind: item.kind, id: item.kind === "story" ? item.row.story_id : item.row.sheet_id });
      setTab("reading");
      if (layout === "board") setSheetOpen(true);
    },
    [layout],
  );

  const openStory = (id: number) => {
    setSelected({ kind: "story", id });
    setReveal(`story:${id}`);
    setTab("reading");
    if (layout === "board") setSheetOpen(true);
    router.replace("/stories", { scroll: false });
  };
  const draftFor = (requestId: number) => {
    chat?.compose(storyCommand(formatKey("request", requestId)));
    router.replace("/stories", { scroll: false });
  };
  const draftWithRene = chat ? () => chat.ask(storyCommand()) : null;

  // J / K through the rows (A), « / » to the search; never while typing or with a modifier.
  useEffect(() => {
    if (layout !== "list") return;
    function onKey(event: KeyboardEvent) {
      if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey || isTyping(event.target)) return;
      if (event.key === "/") {
        event.preventDefault();
        search.current?.focus();
        return;
      }
      const step = event.key === "j" ? 1 : event.key === "k" ? -1 : 0;
      if (step === 0 || rows.length === 0) return;
      event.preventDefault();
      const at = rows.findIndex((item) => itemKey(item) === shownKey);
      const next = rows[Math.min(rows.length - 1, Math.max(0, at + step))];
      setSelected({ kind: next.kind, id: next.kind === "story" ? next.row.story_id : next.row.sheet_id });
      document.querySelector(`[data-review-row="${itemKey(next)}"]`)?.scrollIntoView({ block: "nearest" });
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [layout, rows, shownKey]);

  const counts = items ? viewCounts(applyFilters(items, filters)) : undefined;
  const facets = useMemo(() => (items ? filterFacets(items) : undefined), [items]);
  const reading = (onClose?: () => void) =>
    shown === null ? (
      <EmptyPane />
    ) : shown.kind === "story" ? (
      <StoryWorkspaceById key={keyOf(shown)} id={shown.id} frame="pane" onClose={onClose} />
    ) : (
      <BugSheetPane key={keyOf(shown)} sheetId={shown.id} onClose={onClose} />
    );

  return (
    <div className="flex flex-col gap-4 md:min-h-0 md:flex-1">
      <OnUrlId name="story" onId={openStory} />
      <OnUrlId name="draft" onId={draftFor} />
      <PageHeader
        title={t.screens.stories.title}
        subtitle={t.screens.stories.subtitle}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {draftWithRene && (
              <Button variant="outline" size="sm" title={s.header.draftWithReneHint} onClick={draftWithRene}>
                <ReneMark size={14} tone="current" />
                {s.header.draftWithRene}
              </Button>
            )}
            <BatchButton batch={batch} />
          </div>
        }
      />
      <RunStrip batch={batch} />
      {layout === "list" ? (
        <TwoPanes
          workspace={workspace}
          tab={tab}
          onTab={setTab}
          tabsLabel={s.tabs.label}
          resizeLabel={t.common.panes.resize}
          resizeHint={t.common.panes.resizeHint}
          className="md:min-h-0 md:flex-1 md:overflow-hidden"
          slots={[
            {
              pane: "list",
              id: LIST_ID,
              tab: s.tabs.list,
              minPx: MIN_LIST_PX,
              render: () => (
                <ReviewList
                  id={LIST_ID}
                  state={state}
                  total={items?.length ?? 0}
                  groups={groups}
                  view={shownView}
                  onView={setView}
                  counts={counts}
                  filters={filters}
                  onFilters={onFilters}
                  facets={facets}
                  selected={shownKey}
                  onSelect={select}
                  layout={layout}
                  onLayout={setLayout}
                  onDraft={draftWithRene}
                  now={now}
                  searchRef={search}
                  labels={t.common.panes}
                />
              ),
            },
            {
              pane: "reading",
              id: READING_ID,
              tab: s.tabs.reading,
              minPx: MIN_READING_PX,
              render: () => (
                <div id={READING_ID} className="h-full min-h-0">
                  {reading()}
                </div>
              ),
            },
          ]}
        />
      ) : (
        <>
          <ReviewBoard
            state={state}
            items={filtered}
            filters={filters}
            onFilters={onFilters}
            facets={facets}
            selected={sheetOpen ? shownKey : null}
            onSelect={select}
            layout={layout}
            onLayout={setLayout}
            now={now}
            searchRef={search}
          />
          <Sheet open={sheetOpen && shown !== null} onOpenChange={setSheetOpen}>
            <SheetContent side="right" showCloseButton={false} className="w-full gap-0 p-0 data-[side=right]:w-full data-[side=right]:sm:max-w-[36rem]">
              <SheetTitle className="sr-only">{s.tabs.reading}</SheetTitle>
              {reading(() => setSheetOpen(false))}
            </SheetContent>
          </Sheet>
        </>
      )}
    </div>
  );
}

/** The pane with nothing chosen: what to do, and the keys. */
function EmptyPane() {
  const t = useT();
  const p = t.stories.pane;
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 p-8 text-center text-sm text-muted-foreground">
      <p>{p.none}</p>
      <p className="flex items-center gap-1.5 text-xs">
        <Kbd>J</Kbd> <Kbd>K</Kbd> {p.keys}
      </p>
    </div>
  );
}
