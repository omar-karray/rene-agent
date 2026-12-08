"use client";

import { Fragment } from "react";
import { ChevronRight } from "lucide-react";
import { useT } from "@/components/locale";
import type { Ref } from "@/lib/assistant";
import { parseKey } from "@/lib/keys";
import type { RequestDetail, StoryLink, Theme, WorkItemLink } from "@/lib/product";
import { cn } from "@/lib/utils";
import { useRefTitle } from "./catalog";
import { CHIP, ObjectChip, PanelChip, sideways } from "./object-chip";

/*
 * The chain breadcrumb (TU.3, as chips since TU.9), one for every object view: « FB-397 › TH-1 Export PDF du Gantt ›
 * REQ-1 … › US-1 … › CAD-185 ». Each step is the chat's chip (object-chip.tsx): its key in its type's ink, its title
 * from the catalogue, René's mark before what he named; its card on hover and focus. A feedback, a theme, a request and
 * a story open in the side panel (inside the panel, the step replaces its content; ← comes back), a work item in
 * Plane, in a new tab. A step the object does not have is left out; the object on screen is the current step, filled
 * and no link. A theme with several requests (TU.8: its feature asks, its bug reports) forks: one chip per request,
 * side by side, and the chain goes on from the request one opens. The chips stay on one line that scrolls sideways.
 */

export type ChainStep =
  | { kind: "feedback"; id: number }
  | { kind: "theme"; id: number; label: string }
  | { kind: "request"; id: number }
  | { kind: "requests"; ids: readonly number[] } // a theme's requests, side by side
  | { kind: "story"; id: number }
  | { kind: "plane"; item: WorkItemLink };

type Kind = ChainStep["kind"];

/** The story a chain goes through: the newest pushed one, else the newest (the API lists them newest first). */
export function chainStory(stories: readonly StoryLink[]): StoryLink | null {
  return stories.find((s) => s.plane !== null) ?? stories[0] ?? null;
}

/**
 * A request's part of the chain: its theme, itself, its story, then the work item: the story's once pushed, else the
 * backlog item the request was matched with.
 */
export function requestChain(request: RequestDetail): ChainStep[] {
  const story = chainStory(request.stories);
  const item = story?.plane ?? request.backlog_match;
  const steps: ChainStep[] = [];
  if (request.theme) steps.push({ kind: "theme", id: request.theme.id, label: request.theme.label });
  steps.push({ kind: "request", id: request.id });
  if (story) steps.push({ kind: "story", id: story.story_id });
  if (item) steps.push({ kind: "plane", item });
  return steps;
}

/**
 * A theme's part of the chain: its request's chain when it has one (`request`, its detail, once loaded); its requests
 * side by side when it has several; the theme alone otherwise.
 */
export function themeChain(theme: Pick<Theme, "id" | "label" | "requests">, request?: RequestDetail): ChainStep[] {
  const head: ChainStep = { kind: "theme", id: theme.id, label: theme.label };
  if (theme.requests.length > 1) return [head, { kind: "requests", ids: theme.requests.map((r) => r.id) }];
  return request ? requestChain(request) : [head];
}

export function ChainBreadcrumb({
  steps,
  current,
  className,
}: {
  steps: readonly ChainStep[];
  /** The object on screen: its chip filled, marked as the current step. */
  current: Kind;
  className?: string;
}) {
  const t = useT();
  if (steps.length < 2) return null; // an object alone is no chain
  return (
    <nav aria-label={t.objects.chain.label} className={cn("min-w-0 text-sm", className)}>
      <ol
        onWheel={sideways}
        className="scroll-thin flex min-w-0 items-center gap-1 overflow-x-auto overflow-y-hidden pb-1 text-muted-foreground"
      >
        {steps.map((step, i) => (
          <Fragment key={`${step.kind}:${i}`}>
            {i > 0 && (
              <li aria-hidden className="flex shrink-0">
                <ChevronRight className="size-3.5 opacity-60" />
              </li>
            )}
            <li className="flex shrink-0 items-center gap-1">
              <Step step={step} current={step.kind === current} />
            </li>
          </Fragment>
        ))}
      </ol>
    </nav>
  );
}

function Step({ step, current }: { step: ChainStep; current: boolean }) {
  const c = useT().objects.chain;
  switch (step.kind) {
    case "requests":
      return step.ids.map((id) => <PanelChip key={id} type="request" id={id} />);
    case "theme":
      return <PanelChip type="theme" id={step.id} fallback={step.label} current={current} />;
    case "feedback":
    case "request":
    case "story":
      return <PanelChip type={step.kind} id={step.id} current={current} />;
    case "plane": {
      // Plane's reference (CAD-185) names the work item: its sequence id finds its title in the backlog snapshot.
      const key = step.item.ref ? parseKey(step.item.ref) : null;
      if (!key || key.type !== "backlog") {
        return <span className={cn(CHIP, "font-mono text-muted-foreground")}>{step.item.ref ?? c.planeUnknown}</span>;
      }
      return <WorkItemChip id={key.id} item={step.item} />;
    }
  }
}

/** A work item as a chip: its Plane reference and title (Plane's words: no mark), opening Plane in a new tab. */
function WorkItemChip({ id, item }: { id: number; item: WorkItemLink }) {
  const c = useT().objects.chain;
  const value: Ref = { type: "backlog", id };
  const title = useRefTitle(value);
  const open = c.planeOpen(item.ref ?? c.planeUnknown);
  return <ObjectChip value={value} title={title} href={item.url} label={open} hint={open} />;
}
