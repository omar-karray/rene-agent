"use client";

import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { useLocale } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { useStoryDetail } from "@/lib/objects";
import { AiBlock } from "../../_components/ai";
import { ChangeHistory } from "../../_components/changes";
import { useChatSelection } from "../../_components/chat/chat-context";
import { ErrorNote } from "../../_components/error-note";
import { StoryChain } from "../../_components/story-detail";
import { StoryWorkspaceById } from "../../_components/story-workspace";

/**
 * A story's page (/stories/[id]): its chain (theme → request → story), its title (René's, violet), the workspace (the
 * story whole, its editor and decisions, the same component as the side panel's) and its history. The list stays on
 * /stories.
 */
export function StoryScreen({ id }: { id: string }) {
  const t = DICTIONARIES[useLocale()];
  const storyId = /^\d+$/.test(id) ? Number(id) : null;
  const story = useStoryDetail(storyId);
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
          <p className="text-xs text-muted-foreground">
            {t.stories.heading} <ObjectKey type="story" id={storyId} />
          </p>
          {story.data && (
            <AiBlock>
              <h1 className="text-2xl font-semibold tracking-tight">{story.data.story.title}</h1>
            </AiBlock>
          )}
        </div>
      </div>
      <StoryWorkspaceById id={storyId} />
      {/* A story's own changes, when the change log names it (`GET /changes?target=US-n`). */}
      <ChangeHistory target={formatKey("story", storyId)} quiet />
    </div>
  );
}
