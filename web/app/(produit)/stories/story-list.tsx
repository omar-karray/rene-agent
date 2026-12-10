"use client";

import Link from "next/link";
import { Fragment } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import type { StoryListItem } from "@/lib/product";
import { STORY_TABS, batchGroups, inTab, storyState, type StoryState, type StoryTab } from "@/lib/stories";
import { cn } from "@/lib/utils";
import { PanelLink } from "../_components/feedback-sheet";
import { SignalBadge, type Signal } from "../_components/status";
import { Num } from "../_components/text";
import { TitledKey } from "../_components/titled-key";

const COLUMNS = 5;

const STATE_SIGNAL: Record<StoryState, Signal> = {
  waiting: "attention",
  push_failed: "attention",
  draft: "neutral",
  approved: "ok",
  pushed: "ok",
  rejected: "quiet",
  deleted: "quiet", // never listed (a deleted story leaves every list), named for the type
};

/**
 * The stories, one tab per question the PO asks (review §8.6): « À valider » (grouped by the batch that drafted them),
 * « À renvoyer » (approved, the push failed), « Envoyées », « Rejetées », « Toutes », with code's counts, from one
 * `GET /stories`. A title opens the story's page (/stories/{id}); its request opens in the side panel.
 */
export function StoryList({
  stories,
  tab,
  onTab,
  t,
}: {
  stories: StoryListItem[] | undefined;
  tab: StoryTab;
  onTab: (tab: StoryTab) => void;
  t: Dictionary;
}) {
  const l = t.stories.list;
  const rows = stories ? inTab(stories, tab) : [];
  // The review queue reads by batch (« Lot RUN-812 · 5 stories »); the other tabs as one list.
  const groups = tab === "waiting" ? batchGroups(rows) : [{ batch: null, rows }];
  const grouped = tab === "waiting" && groups.some((g) => g.batch !== null);
  return (
    <section className="flex min-w-0 flex-col gap-3" aria-label={l.label}>
      <Tabs value={tab} onValueChange={(value) => onTab(value as StoryTab)}>
        <TabsList aria-label={l.label} className="flex-wrap">
          {STORY_TABS.map((id) => (
            <TabsTrigger key={id} value={id}>
              {l.tabs[id]}
              {stories && <Num className="text-xs text-muted-foreground">{inTab(stories, id).length}</Num>}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      <div className="overflow-auto rounded-xl border bg-background">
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
                <th scope="col" className="px-3 py-2 font-medium">{l.columns.title}</th>
                <th scope="col" className="px-3 py-2 text-right font-medium">{l.columns.request}</th>
                <th scope="col" className="px-3 py-2 font-medium">{l.columns.status}</th>
                <th scope="col" className="px-3 py-2 text-right font-medium">{l.columns.points}</th>
                <th scope="col" className="px-3 py-2 font-medium">{l.columns.invest}</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {groups.map((group, index) => (
                <Fragment key={`${group.batch ?? "alone"}-${index}`}>
                  {grouped && (
                    <tr className="bg-muted/20">
                      <th scope="colgroup" colSpan={COLUMNS} className="px-3 py-1.5 text-left text-xs font-medium text-muted-foreground">
                        {group.batch !== null ? l.batch(formatKey("run", group.batch), group.rows.length) : l.alone}
                      </th>
                    </tr>
                  )}
                  {group.rows.map((story) => (
                    <StoryRow key={story.story_id} story={story} t={t} />
                  ))}
                </Fragment>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}

function StoryRow({ story, t }: { story: StoryListItem; t: Dictionary }) {
  const l = t.stories.list;
  const state = storyState(story);
  const invest = story.invest_passed === null ? "none" : story.invest_passed ? "passed" : "review";
  return (
    <tr className="align-middle transition-colors hover:bg-muted/50">
      <td className="max-w-md px-3 py-2">
        <Link
          href={`/stories/${story.story_id}`}
          className="rounded font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
          lang="fr"
        >
          {story.title}
        </Link>
      </td>
      <td className="px-3 py-2 text-right">
        <PanelLink
          to={{ kind: "request", id: story.request_id }}
          className="rounded text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <TitledKey type="request" id={story.request_id} />
        </PanelLink>
      </td>
      <td className="px-3 py-2">
        <SignalBadge signal={STATE_SIGNAL[state]} title={story.push_error ?? undefined}>
          {t.stories.state[state]}
        </SignalBadge>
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
