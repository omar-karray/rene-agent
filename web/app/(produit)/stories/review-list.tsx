"use client";

import { type Ref } from "react";
import { Bug, Columns3, LayoutList, ListTodo } from "lucide-react";
import { ReneMark } from "@/components/kit/rene-mark";
import { useLocale, useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { Pane, type PaneLabels } from "@/components/workspace/pane";
import { PRIORITY_OF } from "@/lib/bugs";
import { agoOf } from "@/lib/flux-inbox";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDateMinute, formatDayMonth } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { createLayoutStore } from "@/lib/layout-store";
import {
  DEFAULT_STORY_LAYOUT,
  NO_REVIEW_FILTERS,
  STORY_LAYOUTS,
  STORY_LAYOUT_KEY,
  filterChips,
  itemKey,
  parseStoryLayout,
  reviewState,
  rowFacts,
  rowSeverity,
  type FilterFacets,
  type ForYouGroup,
  type ListView,
  type ReviewFilters,
  type ReviewItem,
  type RowFact,
  type StoryLayout,
} from "@/lib/stories";
import type { RowPhase } from "@/lib/live-changes";
import { cn } from "@/lib/utils";
import { titleByPo } from "@/lib/written-by";
import { PoMark } from "../_components/ai";
import { LiveText, phaseClass, useLiveList, useLiveRow } from "../_components/live/live-text";
import { ReviewMark } from "../_components/review-parts";
import { SignalBadge } from "../_components/status";
import { AppliedFilters, FiltersButton, SearchBox, ViewBar } from "./review-filters";

/*
 * The list (A, « Liste et lecture »; design-2/stories/spec.md item 1, board 7): the pane's header (« Stories 12 » and
 * the layout switch), the view bar, the search and « Filtres », the chips applied, then the rows, « Pour vous » in its
 * groups (« En rédaction », « À valider », « À renvoyer »). A row in Flux's look: the state mark and its time, the title,
 * the key (or « Bug »), the request, the facts on the right (code's, neutral; the warning ones in their ink); the one the
 * pane shows carries the 2 px rule. Also the board's cards (B) and the layout switch, which share the row's parts.
 *
 * Live (`_components/live/`): a story René drafts, or one restored, fades in with its title typed; a deleted one fades
 * out at its place; one the PO edits flashes, theirs. Keyed by the story's key (« US-7 »), as the stream names it.
 */

/** An item's live key: a story's own (« US-7 »); a bug's sheet is named by its request on the stream, never here. */
export const liveKeyOf = (item: ReviewItem) => (item.kind === "story" ? formatKey("story", item.row.story_id) : itemKey(item));

const LAYOUT = createLayoutStore<StoryLayout>(STORY_LAYOUT_KEY, parseStoryLayout, DEFAULT_STORY_LAYOUT);

/** The PO's layout (A or B), remembered per browser like Flux's (`lib/layout-store.ts`). */
export function useStoryLayout(): [StoryLayout, (layout: StoryLayout) => void] {
  return [LAYOUT.useLayout(), (layout) => LAYOUT.write(layout)];
}

const LAYOUT_ICON = { list: LayoutList, board: Columns3 } as const;

/** The layout switch: one small control in the list's header (Flux's layout control). */
export function StoryLayoutMenu({ layout, onLayout }: { layout: StoryLayout; onLayout: (layout: StoryLayout) => void }) {
  const t = useT();
  const l = t.stories.layout;
  const Icon = LAYOUT_ICON[layout === "list" ? "board" : "list"];
  return (
    <DropdownMenu modal={false}>
      <Tooltip>
        <TooltipTrigger asChild>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon-sm" aria-label={l.label} className="text-muted-foreground hover:text-foreground">
              <Icon aria-hidden />
            </Button>
          </DropdownMenuTrigger>
        </TooltipTrigger>
        <TooltipContent side="bottom">{l.label}</TooltipContent>
      </Tooltip>
      <DropdownMenuContent align="end" className="w-52">
        <DropdownMenuLabel>{l.label}</DropdownMenuLabel>
        <DropdownMenuRadioGroup value={layout} onValueChange={(v) => onLayout(v as StoryLayout)}>
          {STORY_LAYOUTS.map((name) => (
            <DropdownMenuRadioItem key={name} value={name}>
              {l.names[name]}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export type ListState = { kind: "loading" } | { kind: "error"; error: Error; onRetry: () => void } | { kind: "ready" };

type ListProps = {
  id: string;
  state: ListState;
  /** Every item (for the empty states), and the rows of the view, filtered, in their groups. */
  total: number;
  groups: { group: ForYouGroup | null; items: ReviewItem[] }[];
  view: ListView;
  onView: (view: ListView) => void;
  counts: Record<ListView, number> | undefined;
  filters: ReviewFilters;
  onFilters: (change: (filters: ReviewFilters) => ReviewFilters) => void;
  facets: FilterFacets | undefined;
  selected: string | null;
  onSelect: (item: ReviewItem) => void;
  layout: StoryLayout;
  onLayout: (layout: StoryLayout) => void;
  onDraft: (() => void) | null;
  now: Date;
  searchRef: Ref<HTMLInputElement>;
  labels: PaneLabels;
};

export function ReviewList(props: ListProps) {
  const { id, state, total, view, onView, counts, filters, onFilters, facets, layout, onLayout, labels } = props;
  const t = useT();
  const s = t.stories;
  return (
    <div className="@container/list h-full min-w-0">
      <Pane
        id={id}
        label={s.list.title}
        title={s.list.title}
        icon={ListTodo}
        side="left"
        count={state.kind === "loading" ? null : total}
        countLabel={state.kind === "loading" ? null : s.list.total(total)}
        actions={<StoryLayoutMenu layout={layout} onLayout={onLayout} />}
        toolbar={
          <div className="flex flex-col gap-2 px-4 pb-3">
            <ViewBar view={view} onView={onView} counts={counts} />
            <div className="flex items-center gap-2">
              <SearchBox q={filters.q} onFilters={onFilters} inputRef={props.searchRef} />
              <FiltersButton filters={filters} onFilters={onFilters} facets={facets} />
            </div>
            <AppliedFilters filters={filters} onFilters={onFilters} />
          </div>
        }
        collapsible={false}
        collapsed={false}
        onToggle={() => undefined}
        labels={labels}
      >
        <ListBody {...props} />
      </Pane>
    </div>
  );
}

function ListBody({ state, total, groups, view, onView, filters, onFilters, selected, onSelect, onDraft, now }: ListProps) {
  const t = useT();
  const s = t.stories;
  if (state.kind === "loading") return <RowsSkeleton />;
  if (state.kind === "error") {
    return (
      <div className="m-4 flex flex-col gap-2 rounded-md border border-warn-line bg-warn-subtle px-3 py-2.5 text-sm text-warn" role="alert">
        <p>{s.error.list}</p>
        <p className="text-xs opacity-75" lang="en">
          {t.common.technicalDetail} {state.error.message}
        </p>
        <Button size="xs" variant="outline" className="self-start" onClick={state.onRetry}>
          {s.error.retry}
        </Button>
      </div>
    );
  }
  if (groups.length === 0) {
    const filtered = filterChips(filters).length > 0 || filters.q.trim() !== "";
    return (
      <div className="flex flex-col items-start gap-3 px-4 py-8 text-sm text-muted-foreground">
        {total === 0 ? (
          <>
            <p>{s.empty.all}</p>
            {onDraft && (
              <Button size="sm" variant="outline" onClick={onDraft}>
                <ReneMark size={14} tone="current" />
                {s.header.draftWithRene}
              </Button>
            )}
          </>
        ) : filtered ? (
          <>
            <p>{s.empty.filtered}</p>
            <Button size="sm" variant="outline" onClick={() => onFilters(() => NO_REVIEW_FILTERS)}>
              {s.filters.clear}
            </Button>
          </>
        ) : view === "forYou" ? (
          <>
            <p>{s.empty.forYou}</p>
            <Button size="sm" variant="outline" onClick={() => onView("all")}>
              {s.empty.seeAll}
            </Button>
          </>
        ) : (
          <p>{view === "sent" ? s.empty.sent : view === "rejected" ? s.empty.rejected : s.empty.all}</p>
        )}
      </div>
    );
  }
  // Bottom padding: the floating assistant (bottom left) never hides the last row.
  return (
    <div className="pb-24">
      {groups.map(({ group, items }) => (
        <section key={group ?? "all"} aria-label={group ? s.groups[group] : s.views.names[view]}>
          {group && (
            <h3 className="flex items-center gap-1.5 border-b px-4 pt-3 pb-1.5 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">
              {s.groups[group]}
              <span className="font-mono tabular-nums">{items.length}</span>
            </h3>
          )}
          <ReviewRows items={items} now={now} selected={selected} onSelect={onSelect} />
        </section>
      ))}
    </div>
  );
}

function RowsSkeleton() {
  return (
    <div aria-hidden className="flex flex-col divide-y">
      {Array.from({ length: 6 }, (_, i) => (
        <div key={i} className="flex flex-col gap-2 px-4 py-3">
          <div className="flex justify-between">
            <Skeleton className="h-3 w-20" />
            <Skeleton className="h-3 w-10" />
          </div>
          <Skeleton className="h-4 w-4/5" />
          <div className="flex justify-between">
            <Skeleton className="h-3 w-28" />
            <Skeleton className="h-3 w-16" />
          </div>
        </div>
      ))}
    </div>
  );
}

/** A group's rows, following live changes: a row comes in fading, goes fading out at its place. */
function ReviewRows({
  items,
  now,
  selected,
  onSelect,
}: {
  items: readonly ReviewItem[];
  now: Date;
  selected: string | null;
  onSelect: (item: ReviewItem) => void;
}) {
  const rows = useLiveList(items, liveKeyOf);
  return (
    <ul className="divide-y border-b">
      {rows.map(({ key, item, phase }) => (
        <ReviewRow key={key} item={item} now={now} open={selected === itemKey(item)} onOpen={() => onSelect(item)} phase={phase} />
      ))}
    </ul>
  );
}

/** A row: the state and its time, the title, then the key (or « Bug »), the request and the facts. */
export function ReviewRow({
  item,
  now,
  open,
  onOpen,
  phase = "steady",
}: {
  item: ReviewItem;
  now: Date;
  open: boolean;
  onOpen: () => void;
  /** A live change brings it (fades in) or takes it (fades out, at its place). */
  phase?: RowPhase;
}) {
  const t = useT();
  const live = item.kind === "story" ? liveKeyOf(item) : null;
  const changed = useLiveRow(live);
  return (
    <li
      className={cn(
        "relative border-l-2 border-l-transparent transition-colors",
        open ? "border-l-foreground bg-muted/50" : "hover:bg-muted/40",
        changed,
        phaseClass(phase),
      )}
    >
      <button
        type="button"
        data-review-row={itemKey(item)}
        aria-current={open || undefined}
        onClick={onOpen}
        className="flex w-full min-w-0 flex-col gap-1.5 px-4 py-3 text-left outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
      >
        <span className="flex min-w-0 items-center gap-2">
          <ReviewMark state={reviewState(item)} />
          {item.row.drafted_at && (
            <span className="ml-auto shrink-0 text-muted-foreground">
              <Ago at={item.row.drafted_at} now={now} />
            </span>
          )}
        </span>
        <span lang="fr" className="line-clamp-2 text-sm leading-5 font-medium text-foreground">
          <ItemTitle item={item} />
        </span>
        <ItemLine item={item} t={t} />
      </button>
    </li>
  );
}

/** An item's title, following live changes when it is a story (René's typed in, the PO's flashed). */
export function ItemTitle({ item }: { item: ReviewItem }) {
  if (item.kind !== "story") return <>{item.row.title}</>;
  return (
    <>
      {titleByPo(item.row) && <PoMark className="mr-1 -mt-0.5 inline" />}
      <LiveText live={{ target: liveKeyOf(item) }} text={item.row.title} lang="fr" />
    </>
  );
}

/** Line 3, shared by the row and the board's card: the key or « Bug », the request, severity, the facts on the right. */
export function ItemLine({ item, t, facts = "all" }: { item: ReviewItem; t: Dictionary; facts?: "all" | "first" }) {
  const r = t.stories.row;
  const state = reviewState(item);
  const severity = item.kind === "bug" ? rowSeverity(item.row) : null;
  const planeRef = item.row.plane_ref;
  const shown = rowFacts(item);
  return (
    <span className="flex min-w-0 items-center gap-2 text-xs text-muted-foreground">
      {item.kind === "story" ? (
        <ObjectKey type="story" id={item.row.story_id} className="shrink-0" />
      ) : (
        <span className="inline-flex shrink-0 items-center gap-1">
          <Bug aria-hidden className="size-3.5" />
          {r.bug}
        </span>
      )}
      <ObjectKey type="request" id={item.row.request_id} title={item.row.request_title} className="shrink-0 rounded border px-1 text-[11px]" />
      {severity && (
        <SignalBadge signal={severity} title={r.severity(severity)} className="h-4 px-1.5 text-[11px]">
          {severity}
        </SignalBadge>
      )}
      <span className="ml-auto flex min-w-0 items-center gap-1 truncate text-right">
        {state === "drafting" ? (
          <span className="truncate">{r.draftingFacts}</span>
        ) : (state === "sent" || state === "fixed" || state === "reopened") && planeRef ? (
          <>
            <span className="shrink-0 font-mono tabular-nums">→ {planeRef}</span>
            {facts === "all" && shown.length > 0 && <Facts facts={shown.slice(0, 1)} t={t} />}
          </>
        ) : (
          <Facts facts={facts === "first" ? shown.slice(0, 1) : shown} t={t} />
        )}
      </span>
    </span>
  );
}

const WARNING_FACTS = new Set<RowFact["kind"]>(["newReports", "pushFailed"]);

/** The facts, joined by « · », each in its ink; past the first, they hide when the list is narrow (362 px). */
function Facts({ facts, t }: { facts: RowFact[]; t: Dictionary }) {
  return (
    <>
      {facts.map((fact, i) => (
        <span
          key={fact.kind}
          className={cn(
            "truncate whitespace-nowrap",
            (WARNING_FACTS.has(fact.kind) || (fact.kind === "invest" && !fact.passed)) && "text-warn",
            i > 0 && "@max-[26rem]/list:hidden",
          )}
        >
          {i > 0 && <span aria-hidden>· </span>}
          {factWords(fact, t)}
        </span>
      ))}
    </>
  );
}

function factWords(fact: RowFact, t: Dictionary): string {
  const f = t.stories.row.facts;
  switch (fact.kind) {
    case "points":
      return f.points(fact.n);
    case "invest":
      return f.invest[fact.passed ? "passed" : "review"];
    case "batch":
      return f.batch(formatKey("run", fact.run));
    case "priority":
      return f.priority(t.chat.bug.priorities[PRIORITY_OF[fact.severity]]);
    case "accounts":
      return f.accounts(fact.n);
    case "toTell":
      return f.toTell(fact.n);
    case "newReports":
      return f.newReports(fact.n);
    case "pushFailed":
      return f.pushFailed;
  }
}

/** When it was drafted, as Flux says a feedback's time: « 2 min », « 1 h », « hier », then the date. */
export function Ago({ at, now }: { at: string; now: Date }) {
  const t = useT();
  const locale = useLocale();
  const a = t.flux.inbox.ago;
  const ago = agoOf(new Date(at), now);
  const text =
    ago.unit === "minutes" ? a.minutes(ago.n) : ago.unit === "hours" ? a.hours(ago.n) : ago.unit === "yesterday" ? a.yesterday : formatDayMonth(at, locale);
  return (
    <time dateTime={at} title={formatDateMinute(at, locale) ?? undefined} className="font-mono text-[11px] whitespace-nowrap tabular-nums">
      {text}
    </time>
  );
}
