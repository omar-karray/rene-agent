"use client";

import Link from "next/link";
import { Tag } from "@/components/kit/panel/tag";
import { ReneIcon } from "@/components/kit/rene-mark";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import type { PlanPlace } from "@/lib/plan";
import { STORY_TONE, backlogLine } from "@/lib/object-panels";
import type { RequestDetail } from "@/lib/product";
import { cn } from "@/lib/utils";
import { workingLabel } from "@/lib/live-work";
import { storyCommand, storyState } from "@/lib/stories";
import { AiText } from "./ai";
import { useChat } from "./chat/chat-context";
import { TriageFacts } from "./bug-triage";
import { PlaneRef } from "./feedback-route";
import { PanelLink } from "./feedback-sheet";
import { useStoryDrafting } from "./live/live-work";
import { ReneWorking } from "./live/rene-work";

/*
 * A request's route in its side panel (design-2/object-panels/spec.md), read the way a need's route reads in the
 * feedback panel (feedback-route.tsx), with no title: where it stands when it has no rank to explain (a bug's place in
 * the « Bugs » lane and the facts behind its severity, or why a feature is not ranked), then the backlog item and how
 * it got there, then its stories with their state, or « Rédiger la story ». A ranked feature's place is its rank,
 * shown just under the route with « Pourquoi ce rang ? » (plan-why.tsx), never twice.
 */

const KEY_LINK =
  "rounded font-mono text-xs font-medium tabular-nums underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50";

export function RequestPanelRoute({
  request,
  place,
  ranked,
  t,
}: {
  request: RequestDetail;
  /** The request's place in the plan under the page's lens, when the plan has it. */
  place: PlanPlace | null;
  /** The rank is shown under the route (`PlanWhy`): no place line here. */
  ranked: boolean;
  t: Dictionary;
}) {
  return (
    <section aria-label={t.objects.request.route} className="flex flex-col gap-3 text-sm">
      {!ranked && <PlaceLine request={request} place={place} t={t} />}
      <BacklogLine request={request} t={t} />
      <Stories request={request} t={t} />
    </section>
  );
}

/** A bug's place and why its severity, or why a feature has no rank. */
function PlaceLine({ request, place, t }: { request: RequestDetail; place: PlanPlace | null; t: Dictionary }) {
  const ft = t.feedback;
  const priority = request.priority;
  if (priority.state === "triaged") {
    // Its severity badge is on the meta line: here, its place in the lane and the facts behind the severity.
    return (
      <div className="flex flex-col gap-1.5">
        <p className="text-muted-foreground">
          {priority.lane ? ft.bugLane(priority.lane.position) : t.plan.panel.bugLane(priority.triage.severity)}
        </p>
        <TriageFacts bug={priority.triage} t={t} />
      </div>
    );
  }
  const why =
    place?.lane === "unscored"
      ? t.plan.reasons[place.item.reason]
      : place?.lane === "bug"
        ? t.plan.panel.bugLane(place.item.severity)
        : priority.state === "unranked"
          ? t.objects.request.unranked[priority.reason]
          : t.plan.panel.notInPlan;
  return <p className="text-muted-foreground">{why}</p>;
}

/** The backlog item, linked to Plane, and how it got there (the backlog check, or a story René pushed). */
function BacklogLine({ request, t }: { request: RequestDetail; t: Dictionary }) {
  const ft = t.feedback;
  const line = backlogLine(request);
  if (line.via === "none") return <p className="text-muted-foreground">{ft.route.notInBacklog}</p>;
  return (
    <p className="flex flex-wrap items-baseline gap-x-1.5 gap-y-0.5">
      <PlaneRef item={line.item} t={t} className="text-sm" />
      {line.via === "story" ? (
        <span className="text-muted-foreground" title={t.objects.request.createdHint(line.story)}>
          {ft.via.story}
        </span>
      ) : (
        <span className="text-muted-foreground" title={t.objects.request.inBacklogHint}>
          {ft.via.request}
        </span>
      )}
    </p>
  );
}

/**
 * René writing a story for the request now (the run's work log, R7): his step and since when, where the request's
 * stories are listed; null when nothing is under way. The story itself lands with the chat's card (`story.drafted`).
 */
export function StoryDrafting({ request, t, className }: { request: number; t: Dictionary; className?: string }) {
  const work = useStoryDrafting(request);
  if (work === null) return null;
  return <ReneWorking label={workingLabel(work, t.live)} since={work.since} className={className} />;
}

/**
 * « Rédiger la story »: no write and no navigation (owner, 2026-12-14): `/story REQ-n` waits in the chat's composer,
 * which opens, and the PO sends it from where they are. Without a chat mounted, Stories opens with the request picked.
 * While René writes one for it, his working line stands in its place (no second draft started meanwhile).
 */
export function DraftStory({ request, t, className }: { request: number; t: Dictionary; className?: string }) {
  const chat = useChat();
  const drafting = useStoryDrafting(request);
  const r = t.objects.request;
  if (drafting !== null) return <StoryDrafting request={request} t={t} className={cn("text-sm", className)} />;
  const label = (
    <>
      <ReneIcon />
      {r.draft}
    </>
  );
  if (chat) {
    return (
      <Button size="sm" className={className} onClick={() => chat.compose(storyCommand(formatKey("request", request)))}>
        {label}
      </Button>
    );
  }
  return (
    <Button asChild size="sm" className={className}>
      <Link href={`/stories?draft=${request}`}>{label}</Link>
    </Button>
  );
}

/** Its stories, newest first: key (opens it in the panel), state, René's title, its work item once pushed (unless the backlog line names it). */
function Stories({ request, t }: { request: RequestDetail; t: Dictionary }) {
  const r = t.objects.request;
  const drafting = useStoryDrafting(request.id) !== null;
  if (request.stories.length === 0) {
    if (request.kind === "bug") return <p className="text-muted-foreground">{r.bugNoStory}</p>;
    return (
      <div className="flex flex-col items-start gap-2">
        <p className="text-muted-foreground">{r.noStory}</p>
        <DraftStory request={request.id} t={t} />
        {!drafting && <p className="text-xs text-muted-foreground">{r.draftHint}</p>}
      </div>
    );
  }
  // The item the backlog line names already: not again on its story's row.
  const line = backlogLine(request);
  const named = line.via === "none" ? null : line.item.id;
  return (
    <ul className="flex flex-col gap-2">
      {drafting && (
        <li>
          <StoryDrafting request={request.id} t={t} className="text-sm" />
        </li>
      )}
      {request.stories.map((story) => {
        const state = storyState(story);
        return (
          <li key={story.story_id} className="flex min-w-0 flex-wrap items-baseline gap-x-2 gap-y-0.5">
            <PanelLink to={{ kind: "story", id: story.story_id }} className={KEY_LINK}>
              <ObjectKey type="story" id={story.story_id} />
            </PanelLink>
            <Tag tone={STORY_TONE[state]} className="self-center">
              {t.stories.state[state]}
            </Tag>
            <AiText lang="fr" className="min-w-0" live={{ target: formatKey("story", story.story_id) }}>
              {story.title}
            </AiText>
            {story.plane && story.plane.id !== named && <PlaneRef item={story.plane} t={t} className="text-xs" />}
          </li>
        );
      })}
    </ul>
  );
}
