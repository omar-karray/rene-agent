"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useT } from "@/components/locale";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useStories } from "@/lib/objects";
import { landingTab, type StoryTab } from "@/lib/stories";
import { ErrorNote } from "../_components/error-note";
import { PageHeader } from "../_components/text";
import { OnUrlId } from "../_components/url-param";
import { BatchPanel } from "./batch-panel";
import { DraftPanel } from "./draft-panel";
import { StoryList } from "./story-list";

/**
 * « User stories » (review §8.6): the list in tabs (what waits for the PO first), and beside it the two ways to get
 * stories: one request (« Une demande ») or the top of the plan (« Rédiger les N premières »). A story opens on its own
 * page, /stories/{id}, or in the side panel from anywhere else.
 */
export function StoriesScreen() {
  const t = useT();
  const router = useRouter();
  const [tab, setTab] = useState<StoryTab | null>(null);
  // `?draft=3`: a request's « Rédiger la story »; the draft panel opens with it picked, nothing is drafted yet.
  const [draftFor, setDraftFor] = useState<number | null>(null);
  const list = useStories();
  // Until the PO picks a tab: what waits for her, else what must be sent again, else every story.
  const shownTab: StoryTab = tab ?? (list.data ? landingTab(list.data) : "waiting");

  return (
    <div className="flex flex-col gap-6">
      {/* `?story=12`, the old address of an open story (links kept in the chat and in notes): its page now. */}
      <OnUrlId name="story" onId={(id) => router.replace(`/stories/${id}`)} />
      <OnUrlId name="draft" onId={setDraftFor} />
      <PageHeader title={t.screens.stories.title} subtitle={t.screens.stories.subtitle} />

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_22rem] xl:grid-cols-[minmax(0,1fr)_26rem]">
        <div className="flex min-w-0 flex-col gap-2">
          <StoryList stories={list.data} tab={shownTab} onTab={setTab} t={t} />
          {list.isError && <ErrorNote error={list.error} />}
        </div>
        <div className="flex min-w-0 flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle>{t.stories.one}</CardTitle>
            </CardHeader>
            <CardContent>
              <DraftPanel key={draftFor ?? "none"} initial={draftFor} t={t} />
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>{t.stories.batch.title}</CardTitle>
            </CardHeader>
            <CardContent>
              <BatchPanel t={t} />
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
