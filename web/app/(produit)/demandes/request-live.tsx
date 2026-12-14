"use client";

import type { ReactNode } from "react";
import { MessageSquareText } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { Skeleton } from "@/components/ui/skeleton";
import type { Dictionary } from "@/lib/i18n/fr";
import { draftKey, formatKey } from "@/lib/keys";
import { outcomeLine, workingLabel, type ObjectWork, type WorkRow } from "@/lib/live-work";
import type { CustomerRequest, StoryListItem } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiBlock, AiText } from "../_components/ai";
import { useReneDrafts, useReneOn, useReneSaved, useRefetchOnWork, useStoryDrafting } from "../_components/live/live-work";
import { ReneFound, ReneWorking, TypedText, WorkLine } from "../_components/live/rene-work";
import { RequestBacklogState } from "../_components/request-detail";
import { SignalBadge } from "../_components/status";

/*
 * René at work on Demandes (R7 board 3, A; the run work log, ADR-126). A request he is writing shows before it exists:
 * its draft card first in the grid (a dashed edge, « REQ-… », the step and its time in his violet, the text under the
 * shimmer, what it comes from in code's counts); its title types in when `write_requests` ends; at the save it takes
 * its key and, once the list is read again, slides to its sorted place (`useFlipLanding`). An existing request shows
 * the step on the line it changes: « rattache 2 besoins » on « Créé à partir de… », « rapproche du backlog » on the
 * backlog line, then what the step found for the API's 30 s. The list view: a draft row first, under the sort line.
 */

/** A request being written, or just saved and not yet in the list: one card's or row's worth. */
export type RequestDraft = {
  /** Its key on screen and for the slide: the draft's run and key, then « REQ-n » once saved. */
  key: string;
  /** Its id once saved; null while it is a draft. */
  id: number | null;
  work: ObjectWork;
};

/** The requests René writes now, then those he just saved that `requests` does not hold yet, oldest first. */
export function useRequestDrafts(requests: readonly Pick<CustomerRequest, "id">[] | undefined): RequestDraft[] {
  const drafts = useReneDrafts("request");
  const saved = useReneSaved("request");
  // the list is read again once a save lands: the new request takes its sorted place
  useRefetchOnWork(SAVES_A_REQUEST, REQUEST_KEYS);
  const held = new Set(requests?.map((r) => r.id));
  return [
    ...drafts.map((d) => ({ key: `draft:${d.run_id}:${d.draft}`, id: null, work: d })),
    ...saved.filter((s) => !held.has(s.id)).map((s) => ({ key: formatKey("request", s.id), id: s.id, work: s.work })),
  ];
}

const SAVES_A_REQUEST = (row: WorkRow) => row.kind === "request" && row.phase === "end" && row.step === "save_requests";
const REQUEST_KEYS = [["requests"], ["request"], ["plan"]] as const;

const num = (v: unknown) => (typeof v === "number" ? v : null);
const text = (v: unknown) => (typeof v === "string" && v !== "" ? v : null);

/** The counts a draft comes with (`write_requests`' start): its needs, its accounts. */
function draftCounts(work: ObjectWork): { needs: number; accounts: number } | null {
  const needs = Array.isArray(work.facts.needs) ? work.facts.needs.length : null;
  return needs === null ? null : { needs, accounts: num(work.facts.accounts) ?? 0 };
}

/** A draft's card: first in the grid, its key « REQ-… » until saved, the step, the title typed or the shimmer. */
export function DraftRequestCard({ draft, t }: { draft: RequestDraft; t: Dictionary }) {
  const { work } = draft;
  const title = text(work.facts.title);
  const counts = draftCounts(work);
  const matched = work.step === "match_to_backlog" && work.phase !== "start" ? outcomeLine(work, t.live) : null;
  return (
    <li
      data-live-key={draft.key}
      data-rene-draft=""
      aria-busy={draft.id === null}
      className="relative flex animate-in flex-col gap-3 rounded-xl border border-dashed border-ai/40 bg-background p-4 duration-300 fade-in-0"
    >
      <div className="flex items-center gap-2 text-xs">
        {draft.id === null ? (
          <span className="font-mono text-[12px] text-muted-foreground">{draftKey("request")}</span>
        ) : (
          <ObjectKey type="request" id={draft.id} />
        )}
        <span className="ml-auto flex min-w-0 justify-end">
          {work.phase === "start" ? <ReneWorking label={workingLabel(work, t.live)} since={work.since} /> : null}
        </span>
      </div>
      <AiBlock className="flex min-w-0 flex-col gap-2">
        {title !== null ? (
          <h3 lang="fr" className="leading-snug font-medium">
            <AiText lang="fr">
              <TypedText text={title} />
            </AiText>
          </h3>
        ) : (
          <div aria-hidden className="flex flex-col gap-2 py-0.5">
            <Skeleton className="h-4 w-4/5" />
            <Skeleton className="h-4 w-1/2" />
          </div>
        )}
        <div aria-hidden className="flex flex-col gap-1.5">
          <Skeleton className="h-3 w-full" />
          <Skeleton className="h-3 w-3/5" />
        </div>
      </AiBlock>
      <p className="text-xs text-muted-foreground">
        {matched !== null ? <ReneFound text={matched} sentence /> : t.live.matchNext}
      </p>
      {counts && (
        <p className="mt-auto inline-flex items-center gap-1.5 text-sm text-muted-foreground">
          <MessageSquareText className="size-3.5 shrink-0" aria-hidden />
          {t.live.fromNeeds(counts.needs, counts.accounts)}
        </p>
      )}
    </li>
  );
}

/** A draft's row in the list view: first under the sort line, the step on the left, code's counts on the right. */
export function DraftRequestRow({ draft, t }: { draft: RequestDraft; t: Dictionary }) {
  const { work } = draft;
  const title = text(work.facts.title);
  const counts = draftCounts(work);
  return (
    <tr data-live-key={draft.key} data-rene-draft="" className="animate-in bg-ai-muted/40 duration-300 fade-in-0">
      <td className="px-3 py-2 align-middle">
        {draft.id === null ? (
          <span className="font-mono text-xs text-muted-foreground">{draftKey("request")}</span>
        ) : (
          <ObjectKey type="request" id={draft.id} className="text-xs" />
        )}
      </td>
      <td className="px-3 py-2">
        <span className="flex min-w-0 items-center gap-3">
          {work.phase === "start" && <ReneWorking label={workingLabel(work, t.live)} since={work.since} className="shrink-0 text-xs" />}
          {title !== null ? (
            <span lang="fr" className="min-w-0 truncate font-medium">
              <TypedText text={title} />
            </span>
          ) : (
            <Skeleton aria-hidden className="h-3.5 w-64 max-w-full" />
          )}
        </span>
      </td>
      <td colSpan={5} className="px-3 py-2 text-left text-xs whitespace-nowrap text-muted-foreground">
        {counts && t.live.fromNeeds(counts.needs, counts.accounts)}
      </td>
    </tr>
  );
}

/** Steps that work on a saved request's backlog line, and those on its evidence line. */
const BACKLOG_STEPS: ReadonlySet<string> = new Set(["match_to_backlog"]);
const EVIDENCE_STEPS: ReadonlySet<string> = new Set(["attach_to_requests", "save_requests"]);

/** The card's backlog line: « rapproche du backlog » while matched, what was found for 30 s, else today's state. */
export function RequestBacklogLine({ request, t }: { request: CustomerRequest; t: Dictionary }) {
  const work = useReneOn("request", request.id);
  if (work !== null && BACKLOG_STEPS.has(work.step)) return <WorkLine work={work} sentence />;
  return <RequestBacklogState request={request} t={t} />;
}

/**
 * The card's evidence words: « rattache 2 besoins » while needs join it (the step replaces the words), then today's
 * « Créé à partir de… » with code's « +2 » for the API's 30 s.
 */
export function RequestEvidenceWords({ request, t }: { request: CustomerRequest; t: Dictionary }) {
  const work = useReneOn("request", request.id);
  const live = work !== null && EVIDENCE_STEPS.has(work.step) ? work : null;
  if (live?.phase === "start") return <ReneWorking label={workingLabel(live, t.live)} since={live.since} className="text-sm" />;
  const grew = live?.phase === "end" ? num(live.outcome.attached) : null;
  return (
    <span className={cn(grew !== null && "inline-flex items-center gap-1.5")}>
      {t.themes.builtFrom(request.evidence_count, request.accounts)}
      {grew !== null && (
        <span title={t.live.grew(grew)} className="font-mono text-[11px] text-muted-foreground tabular-nums">
          +{grew}
        </span>
      )}
    </span>
  );
}

/**
 * The row's stories: « en rédaction » while René writes one for the request (his step, from the run's work log, as the
 * request's panel shows it), else their count and « à relire ». `none`: what the row shows with no story.
 */
export function RequestStoriesWords({
  request,
  stories,
  none = null,
  t,
}: {
  request: number;
  stories: readonly StoryListItem[];
  none?: ReactNode;
  t: Dictionary;
}) {
  const work = useStoryDrafting(request);
  if (work !== null) return <ReneWorking label={workingLabel(work, t.live)} since={work.since} />;
  if (stories.length === 0) return none;
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5 text-muted-foreground">
      {t.catalogue.stories(stories.length)}
      {stories.some((s) => s.waiting) && <SignalBadge signal="neutral">{t.dashboard.stories.review}</SignalBadge>}
    </span>
  );
}
