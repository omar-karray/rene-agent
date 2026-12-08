"use client";

import { Fragment, type ReactNode } from "react";
import { ChevronRight, ExternalLink } from "lucide-react";
import { useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import type { RequestDetail, StoryLink, Theme, WorkItemLink } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiText } from "./ai";
import { PanelLink } from "./feedback-sheet";

/*
 * The chain breadcrumb (TU.3), one for every object view: « Retour #397 › Thème Export PDF du Gantt › Demande #1 ›
 * Story #1 › CAD-185 ». Each step is a link when its object is known: a feedback, a theme, a request and a story open
 * in the side panel (inside the panel, the step replaces its content; ← comes back), a work item in Plane. A step the
 * object does not have is left out; the object on screen is the current step, plain. The theme's name is the model's
 * (its spark); ids and refs are code's. A theme with two requests (TU.8: its feature asks, its bug reports) forks: the
 * chain stops at « Demande #1 · Demande #2 », each a link, and goes on from the request one opens.
 */

export type ChainStep =
  | { kind: "feedback"; id: number }
  | { kind: "theme"; id: number; label: string }
  | { kind: "request"; id: number }
  | { kind: "requests"; ids: readonly number[] } // a theme's two requests, side by side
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
 * A theme's part of the chain: its request's chain when it has one (`request`, its detail, once loaded); both requests
 * side by side when it has two; the theme alone otherwise.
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
  /** The object on screen: shown plain, marked as the current step. */
  current: Kind;
  className?: string;
}) {
  const t = useT();
  if (steps.length < 2) return null; // an object alone is no chain
  return (
    <nav aria-label={t.objects.chain.label} className={cn("text-sm", className)}>
      <ol className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-muted-foreground">
        {steps.map((step, i) => (
          <Fragment key={`${step.kind}:${i}`}>
            {i > 0 && (
              <li aria-hidden className="flex">
                <ChevronRight className="size-3.5 opacity-60" />
              </li>
            )}
            <li className="min-w-0">
              <Step step={step} current={step.kind === current} />
            </li>
          </Fragment>
        ))}
      </ol>
    </nav>
  );
}

const LINK =
  "rounded underline-offset-4 outline-none hover:text-foreground hover:underline focus-visible:ring-3 focus-visible:ring-ring/50";

function Step({ step, current }: { step: ChainStep; current: boolean }) {
  const t = useT();
  const c = t.objects.chain;
  if (step.kind === "requests") {
    return (
      <span className="font-mono tabular-nums">
        {step.ids.map((id, i) => (
          <Fragment key={id}>
            {i > 0 && <span aria-hidden> · </span>}
            <PanelLink to={{ kind: "request", id }} className={LINK}>
              <ObjectKey type="request" id={id} />
            </PanelLink>
          </Fragment>
        ))}
      </span>
    );
  }
  const text: ReactNode =
    step.kind === "feedback" ? (
      <ObjectKey type="feedback" id={step.id} />
    ) : step.kind === "theme" ? (
      <span>
        {c.theme} <AiText lang="fr">{step.label}</AiText>
      </span>
    ) : step.kind === "request" ? (
      <ObjectKey type="request" id={step.id} />
    ) : step.kind === "story" ? (
      <ObjectKey type="story" id={step.id} />
    ) : (
      step.item.ref ? (
        <ObjectKey type="backlog" label={step.item.ref} />
      ) : (
        <span className="font-mono tabular-nums">{c.planeUnknown}</span>
      )
    );
  if (current) {
    return (
      <span aria-current="page" className="font-medium text-foreground">
        {text}
      </span>
    );
  }
  switch (step.kind) {
    case "feedback":
    case "theme":
    case "request":
    case "story":
      return (
        <PanelLink to={{ kind: step.kind, id: step.id }} className={LINK}>
          {text}
        </PanelLink>
      );
    case "plane":
      return step.item.url ? (
        <a
          href={step.item.url}
          target="_blank"
          rel="noreferrer"
          aria-label={c.planeOpen(step.item.ref ?? c.planeUnknown)}
          className={cn(LINK, "inline-flex items-center gap-1")}
        >
          {text}
          <ExternalLink className="size-3" aria-hidden />
        </a>
      ) : (
        text
      );
  }
}
