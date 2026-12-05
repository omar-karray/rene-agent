"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useT } from "@/components/locale";
import { Skeleton } from "@/components/ui/skeleton";
import { useStories, useStoryDetail } from "@/lib/objects";
import { outcomeView, type StoryOutcome, type StoryView } from "@/lib/product";
import { useChatSelection } from "../_components/chat/chat-context";
import { ErrorNote } from "../_components/error-note";
import { PageHeader } from "../_components/text";
import { OnUrlId } from "../_components/url-param";
import { DraftPanel } from "./draft-panel";
import { StoryEditor } from "./story-editor";
import { StoryList, type StoryTab } from "./story-list";

/**
 * « User stories » (T7.3): the stories in tabs (what waits for the PO first), a new draft beside them, and the open
 * story below with its checks. The open story is the one the PO picked, the assistant's `?story=12`, or else the
 * newest one waiting: a PO who opens the screen lands on what needs a decision.
 */
export function StoriesScreen() {
  const t = useT();
  const queryClient = useQueryClient();
  const [picked, setPicked] = useState<number | null>(null);
  const [tab, setTab] = useState<StoryTab | null>(null);
  // `?draft=3`: a request's « Rédiger la story »; the draft panel opens with it picked, nothing is drafted yet.
  // (`?request=` is the side panel's address on every page.)
  const [draftFor, setDraftFor] = useState<number | null>(null);
  // Plane's readable ref and the export key come with the decision's answer only (`GET /stories/{id}` has neither).
  const [outcome, setOutcome] = useState<StoryOutcome | null>(null);

  const list = useStories();
  const firstWaiting = list.data?.find((s) => s.waiting)?.story_id ?? null;
  // Until the PO picks one, the newest waiting story. Every answer pins the story it is about (`show`), so approving
  // it does not jump to the next one.
  const storyId = picked ?? firstWaiting;
  // Until the PO picks a tab: « En attente » when something waits, else « Toutes » (and its empty state).
  const shownTab: StoryTab = tab ?? (list.data && firstWaiting === null ? "all" : "waiting");

  const story = useStoryDetail(storyId);
  useChatSelection("story", storyId);

  const show = (answer: StoryOutcome, requestId: number) => {
    queryClient.setQueryData<StoryView>(["story", answer.story_id], outcomeView(answer, requestId));
    void queryClient.invalidateQueries({ queryKey: ["stories"] });
    setOutcome(answer);
    setPicked(answer.story_id);
  };

  return (
    <div className="flex flex-col gap-6">
      {/* `?story=12`: the assistant's « Ouvrir dans l'éditeur », a request's or a chain's link. Shown in « Toutes »,
          the one tab sure to list it. */}
      <OnUrlId
        name="story"
        onId={(id) => {
          setPicked(id);
          setTab("all");
        }}
      />
      <OnUrlId name="draft" onId={setDraftFor} />
      <PageHeader title={t.screens.stories.title} subtitle={t.screens.stories.subtitle} />

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_22rem] xl:grid-cols-[minmax(0,1fr)_26rem]">
        <div className="flex min-w-0 flex-col gap-2">
          <StoryList
            stories={list.data}
            tab={shownTab}
            onTab={setTab}
            selected={storyId}
            onSelect={setPicked}
            t={t}
          />
          {list.isError && <ErrorNote error={list.error} />}
        </div>
        <DraftPanel key={draftFor ?? "none"} initial={draftFor} t={t} onDrafted={show} />
      </div>

      {storyId === null ? (
        list.data &&
        list.data.length > 0 && (
          <p className="rounded-xl border border-dashed px-4 py-8 text-center text-sm text-muted-foreground">
            {t.stories.list.pickOne}
          </p>
        )
      ) : story.isPending ? (
        <div className="flex flex-col gap-3" aria-busy>
          <Skeleton className="h-7 w-64" />
          <Skeleton className="h-96 w-full" />
        </div>
      ) : story.isError ? (
        <ErrorNote error={story.error} byStatus={{ 404: t.stories.errors.notFound }} />
      ) : (
        <StoryEditor
          // A new answer from the server (a new draft, a decision) resets the PO's working copy.
          key={`${story.data.story_id}:${story.data.status}:${JSON.stringify(story.data.story)}`}
          view={story.data}
          outcome={outcome?.story_id === story.data.story_id ? outcome : null}
          onAnswer={show}
          t={t}
        />
      )}
    </div>
  );
}
