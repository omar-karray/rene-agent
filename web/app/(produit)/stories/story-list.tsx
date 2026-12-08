"use client";

import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { Dictionary } from "@/lib/i18n/fr";
import type { StoryListItem, StoryStatus } from "@/lib/product";
import { cn } from "@/lib/utils";
import { PanelLink } from "../_components/feedback-sheet";
import { SignalBadge, type Signal } from "../_components/status";
import { Num } from "../_components/text";
import { TitledKey } from "../_components/titled-key";

export const STORY_TABS = ["waiting", "sent", "rejected", "all"] as const;
export type StoryTab = (typeof STORY_TABS)[number];

/** Which rows a tab holds: filters by equality on what the API said, in the API's order (newest first). */
const IN_TAB: Record<StoryTab, (story: StoryListItem) => boolean> = {
  waiting: (s) => s.waiting,
  sent: (s) => s.status === "approved" || s.status === "pushed",
  rejected: (s) => s.status === "rejected",
  all: () => true,
};

export function inTab(stories: readonly StoryListItem[], tab: StoryTab): StoryListItem[] {
  return stories.filter(IN_TAB[tab]);
}

const STATUS_SIGNAL: Record<StoryStatus, Signal> = {
  draft: "neutral",
  approved: "ok",
  pushed: "ok",
  rejected: "neutral",
};

/**
 * The stories, one tab per question the PO asks (« what waits for me? », « what went to Plane? »), from one
 * `GET /stories`. A row opens the story below; the open one is marked.
 */
export function StoryList({
  stories,
  tab,
  onTab,
  selected,
  onSelect,
  t,
}: {
  stories: StoryListItem[] | undefined;
  tab: StoryTab;
  onTab: (tab: StoryTab) => void;
  selected: number | null;
  onSelect: (id: number) => void;
  t: Dictionary;
}) {
  const l = t.stories.list;
  const rows = stories ? inTab(stories, tab) : [];
  return (
    <section className="flex min-w-0 flex-col gap-3" aria-label={l.label}>
      <Tabs value={tab} onValueChange={(value) => onTab(value as StoryTab)}>
        <TabsList aria-label={l.label}>
          {STORY_TABS.map((id) => (
            <TabsTrigger key={id} value={id}>
              {l.tabs[id]}
              {stories && <Num className="text-xs text-muted-foreground">{inTab(stories, id).length}</Num>}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      <div className="max-h-80 overflow-auto rounded-xl border bg-background">
        {!stories ? (
          <div className="flex flex-col gap-2 p-3">
            <Skeleton className="h-6 w-full" />
            <Skeleton className="h-6 w-full" />
            <Skeleton className="h-6 w-2/3" />
          </div>
        ) : rows.length === 0 ? (
          <p className="px-3 py-6 text-center text-sm text-muted-foreground">{l.empty[tab]}</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="sticky top-0 border-b bg-muted/40 text-left text-xs text-muted-foreground backdrop-blur">
              <tr>
                <th scope="col" className="px-3 py-2 font-medium">
                  {l.columns.title}
                </th>
                <th scope="col" className="px-3 py-2 text-right font-medium">
                  {l.columns.request}
                </th>
                <th scope="col" className="px-3 py-2 font-medium">
                  {l.columns.status}
                </th>
                <th scope="col" className="px-3 py-2 text-right font-medium">
                  {l.columns.points}
                </th>
                <th scope="col" className="px-3 py-2 font-medium">
                  {l.columns.invest}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {rows.map((story) => (
                <StoryRow
                  key={story.story_id}
                  story={story}
                  open={story.story_id === selected}
                  onSelect={onSelect}
                  t={t}
                />
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}

function StoryRow({
  story,
  open,
  onSelect,
  t,
}: {
  story: StoryListItem;
  open: boolean;
  onSelect: (id: number) => void;
  t: Dictionary;
}) {
  const l = t.stories.list;
  const invest = story.invest_passed === null ? "none" : story.invest_passed ? "passed" : "review";
  return (
    <tr
      // The whole row is the target for a pointer; the title's button is the keyboard's.
      onClick={() => onSelect(story.story_id)}
      className={cn("cursor-pointer align-middle transition-colors hover:bg-muted/50", open && "bg-muted")}
    >
      <td className="max-w-md px-3 py-2">
        <button
          type="button"
          aria-current={open ? "true" : undefined}
          onClick={(e) => {
            e.stopPropagation();
            onSelect(story.story_id);
          }}
          className="text-left font-medium outline-none hover:underline focus-visible:underline"
          lang="fr"
        >
          {story.title}
        </button>
      </td>
      <td className="px-3 py-2 text-right">
        <PanelLink
          to={{ kind: "request", id: story.request_id }}
          onClick={(e) => e.stopPropagation()}
          className="rounded text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <TitledKey type="request" id={story.request_id} />
        </PanelLink>
      </td>
      <td className="px-3 py-2">
        <span className="flex flex-wrap items-center gap-1">
          <SignalBadge signal={STATUS_SIGNAL[story.status]}>{t.stories.statusShort[story.status]}</SignalBadge>
          {story.waiting && <SignalBadge signal="attention">{l.toReview}</SignalBadge>}
        </span>
      </td>
      <td className="px-3 py-2 text-right">
        <Num>{story.points ?? "—"}</Num>
      </td>
      <td className="px-3 py-2">
        <SignalBadge
          signal={invest === "passed" ? "ok" : invest === "review" ? "attention" : "neutral"}
          title={l.investTitle[invest]}
          className={cn(invest === "none" && "text-muted-foreground")}
        >
          {l.invest[invest]}
        </SignalBadge>
      </td>
    </tr>
  );
}
