"use client";

import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { ReneMark } from "@/components/kit/rene-mark";
import { useLocale } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { useStoryDetail } from "@/lib/objects";
import { storyCommand } from "@/lib/stories";
import { AiBlock } from "../../_components/ai";
import { useChat, useChatSelection } from "../../_components/chat/chat-context";
import { ErrorNote } from "../../_components/error-note";
import { StoryChain } from "../../_components/story-detail";
import { StoryWorkspaceById } from "../../_components/story-workspace";

/**
 * A story's page (/stories/[id]): its chain (theme → request → story), its title (René's, violet) with « Revoir avec
 * René », then the story whole (the same component as the reading pane's and the side panel's, its history in
 * « Détails »). The list stays on /stories.
 */
export function StoryScreen({ id }: { id: string }) {
  const t = DICTIONARIES[useLocale()];
  const storyId = /^\d+$/.test(id) ? Number(id) : null;
  const story = useStoryDetail(storyId);
  const chat = useChat();
  useChatSelection("story", storyId); // René's context: « this story »

  if (storyId === null) {
    return <ErrorNote error={new ApiError(404, `not a story id: ${id}`)} byStatus={{ 404: t.stories.errors.notFound }} />;
  }
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Button asChild variant="ghost" size="sm" className="w-fit">
          <Link href="/stories">
            <ArrowLeft aria-hidden />
            {t.screens.stories.title}
          </Link>
        </Button>
        {story.data && <StoryChain view={story.data} />}
        <div className="flex max-w-4xl flex-col gap-1">
          <p className="flex items-center gap-2 text-xs text-muted-foreground">
            {t.stories.heading} <ObjectKey type="story" id={storyId} />
            {chat && (
              <Button variant="ghost" size="sm" className="ml-2" onClick={() => chat.ask(storyCommand(formatKey("story", storyId)))}>
                <ReneMark size={14} tone="current" />
                {t.stories.pane.reviewWithRene}
              </Button>
            )}
          </p>
          {story.data && (
            <AiBlock>
              <h1 className="text-2xl font-semibold tracking-tight">{story.data.story.title}</h1>
            </AiBlock>
          )}
        </div>
      </div>
      <StoryWorkspaceById id={storyId} frame="page" />
    </div>
  );
}
