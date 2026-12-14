"use client";

import { useEffect, useRef } from "react";
import { ListOrdered } from "lucide-react";
import { Tag } from "@/components/kit/panel/tag";
import { useLocale } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { DropdownMenuItem } from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { flaggedFeedback } from "@/lib/object-panels";
import { useRequestDetail } from "@/lib/objects";
import { placeOf } from "@/lib/plan";
import type { BugTriage, CustomerRequest, RequestDetail, RequestKind } from "@/lib/product";
import { storyState, type StoryState } from "@/lib/stories";
import { cn } from "@/lib/utils";
import { titleByPo } from "@/lib/written-by";
import { IsolatedTag } from "./request-tags";
import { usePlan } from "../priorisation/use-plan";
import { AiText } from "./ai";
import { LiveText } from "./live/live-text";
import { RequestEditMenu, RequestGone } from "./analysis-edit";
import { BacklogSentence } from "./backlog-key";
import { SeverityBadge } from "./bug-triage";
import { useCreatedItem } from "./catalog";
import { KindSwitch } from "./edit/request-edit";
import { ErrorNote } from "./error-note";
import { PlaneRef } from "./feedback-route";
import { PanelLink, SheetLink, usePanelPageContext } from "./feedback-sheet";
import { FlaggedCallout, ObjectDetails, ObjectPanelSkeleton, ReneWrote } from "./object-panel-parts";
import { PanelChip } from "./object-chip";
import { PlanWhy } from "./plan-why";
import { RequestEvidenceCards } from "./request-evidence";
import { useStoryDrafting } from "./live/live-work";
import { DraftStory, RequestPanelRoute, StoryDrafting } from "./request-route";
import { SignalBadge, type Signal } from "./status";

/*
 * A « demande » in the side panel (TU.6), in the feedback panel's direction (design-2/object-panels/spec.md): what
 * the Priorisation page ranks and what becomes a user story. Top to bottom, under the header (its title, René's, and
 * « Plus d'actions »: merge, move, « Pas une demande »): one meta line (its kind or a bug's severity, its theme or
 * « signal isolé », the feedback and accounts behind it), the flag as a calm callout when some of its feedback spoke
 * to the AI, René's description under his state line, its route (a bug's place, the backlog item, the stories), a
 * feature's rank and « Pourquoi ce rang ? » (plan-why.tsx: the place, the formula, René's explanation, the factors,
 * the ceiling, the what-if, the PO's correction), its evidence as cards (each feedback with the needs René read in it and
 * its quote), and « Détails », folded (the change history). On Priorisation, the rank follows the lens and the what-if
 * the page shows (`usePanelPage`). The page (/demandes/[id]) keeps its own sections; the pieces below are shared.
 */

const STORY_SIGNAL: Record<StoryState, Signal> = {
  waiting: "attention",
  push_failed: "attention",
  draft: "neutral",
  approved: "ok",
  pushed: "ok",
  set_aside: "neutral",
  deleted: "quiet", // never listed (a deleted story leaves every list), named for the type
};

/** The small neutral « Demande » tag, the same wherever a request is named. */
export function RequestTag({ t, className }: { t: Dictionary; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex h-4 shrink-0 items-center rounded border bg-background px-1 font-sans text-[10px] leading-none font-medium tracking-wide text-muted-foreground uppercase",
        className,
      )}
    >
      {t.chat.requestTag}
    </span>
  );
}

/**
 * A request's kind, the same wherever it is listed (the Demandes table, a theme's « Ses demandes », a chip's card): a
 * feature in a quiet neutral outline, a bug by its severity once triaged (`GET /triage`, status.tsx draws S1 and S2
 * with their red mark), else plain « Bug ».
 */
export function RequestKindBadge({ kind, bug, t }: { kind: RequestKind; bug?: BugTriage; t: Dictionary }) {
  if (kind === "bug") {
    return bug ? <SeverityBadge bug={bug} t={t} /> : <SignalBadge signal="S3">{t.catalogue.bug}</SignalBadge>;
  }
  return <SignalBadge signal="quiet">{t.catalogue.feature}</SignalBadge>;
}

/**
 * Where a request stands in the Plane backlog, as its theme's badges say it (TU.6's rule): matched with an item by
 * the backlog check, created there by an approved story, or not yet there.
 */
export function RequestBacklogState({ request, t }: { request: CustomerRequest; t: Dictionary }) {
  const created = useCreatedItem(request);
  if (request.matched_ref) {
    return (
      <span>
        <BacklogSentence text={t.catalogue.inBacklog(request.matched_ref)} refText={request.matched_ref} />
      </span>
    );
  }
  if (created) {
    return (
      <span title={t.objects.request.createdHint(created.story)}>
        {created.ref ? (
          <BacklogSentence text={t.catalogue.inBacklog(created.ref)} refText={created.ref} />
        ) : (
          t.themes.createdNoRef(created.story)
        )}
      </span>
    );
  }
  return <span className="text-muted-foreground">{t.themes.newNeed}</span>;
}

export function RequestPanel({ id, focus }: { id: number; focus: "why" | null }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const page = usePanelPageContext();
  const lens = page?.plan?.lens ?? null;
  const detail = useRequestDetail(id, lens);
  // The plan under the page's lens (already in the cache on Priorisation): the request's place, why, and on
  // Priorisation the « Simuler » fields of the page's what-if.
  const plan = usePlan(lens);
  const why = useRef<HTMLDivElement>(null);
  const ready = detail.isSuccess && !plan.isPending;
  useEffect(() => {
    if (ready && focus === "why") why.current?.scrollIntoView({ block: "start" });
  }, [ready, focus]);

  if (detail.isPending) return <ObjectPanelSkeleton />;
  if (detail.isError) {
    const notFound = <ErrorNote error={detail.error} byStatus={{ 404: t.objects.request.notFound }} />;
    return detail.error instanceof ApiError && detail.error.status === 404 ? <RequestGone id={id} fallback={notFound} /> : notFound;
  }
  const request = detail.data;
  const needs = request.needs ?? [];
  const place = placeOf(plan.data, id);
  const feature = place?.lane === "feature" ? place.item : null;
  // A feature while the plan loads: its rank's place, so the route does not say « not ranked » first.
  const rankComing = plan.isPending && request.kind === "feature";
  return (
    <div className="flex flex-col gap-6">
      <RequestMeta request={request} t={t} />
      <FlaggedCallout of="request" ids={flaggedFeedback(needs)} t={t} />
      {/* Written by the model (write_requests), French in both locales; the title is the panel's title. */}
      <ReneWrote by={request.generated_by} t={t}>
        <p className="text-sm leading-relaxed">
          <LiveText live={{ target: formatKey("request", request.id), field: "summary" }} text={request.description} />
        </p>
      </ReneWrote>
      <RequestPanelRoute request={request} place={place} ranked={feature !== null || rankComing} t={t} />
      {feature && plan.data ? (
        <div ref={why} className="scroll-mt-4">
          <PlanWhy
            item={feature}
            outOf={plan.data.features.length}
            lens={lens}
            whatIf={page?.plan?.whatIf}
            locale={locale}
            t={t}
          />
        </div>
      ) : (
        rankComing && <Skeleton className="h-24 w-full rounded-lg" />
      )}
      {plan.isError && <ErrorNote error={plan.error} tone="warn" />}
      <RequestEvidenceCards requestId={request.id} needs={needs} locale={locale} t={t} />
      <ObjectDetails type="request" id={request.id} t={t} />
    </div>
  );
}

/**
 * One line, no title (the feedback panel's meta line): its kind (a bug by its severity) and the PO's switch beside it,
 * how many feedback and accounts back it (the API's counts), and the theme that carries it or « signal isolé ».
 */
function RequestMeta({ request, t }: { request: RequestDetail; t: Dictionary }) {
  const triaged = request.priority.state === "triaged" ? request.priority.triage : undefined;
  return (
    <p className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-xs text-muted-foreground">
      <span className="inline-flex items-center gap-0.5">
        {triaged ? <SeverityBadge bug={triaged} t={t} /> : <Tag tone="neutral">{t.catalogue[request.kind]}</Tag>}
        {/* Feature ↔ bug (R5): the PO's edit, beside the tag it changes. */}
        <KindSwitch request={request} t={t} />
      </span>
      <span className="tabular-nums">{t.themes.volume(request.evidence_count, request.accounts)}</span>
      {request.theme ? (
        <PanelChip type="theme" id={request.theme.id} fallback={request.theme.label} className="ml-1 max-w-72 min-w-0 shrink" />
      ) : (
        <IsolatedTag t={t} />
      )}
    </p>
  );
}

/**
 * The request's actions in the panel's header (« Plus d'actions »): merge, move, « Pas une demande », and away from
 * Priorisation's what-if, « Voir dans Priorisation ». Read from the same query as the panel's body.
 */
export function RequestActions({ id }: { id: number }) {
  const t = DICTIONARIES[useLocale()];
  const page = usePanelPageContext();
  const detail = useRequestDetail(id, page?.plan?.lens ?? null);
  if (!detail.data) return null;
  const request = detail.data;
  return (
    <RequestEditMenu
      request={{ id: request.id, title: request.title, theme_id: request.theme?.id ?? null }}
      t={t}
      icon
      className="shrink-0"
      extra={
        !page?.plan?.whatIf && (
          <DropdownMenuItem asChild>
            <SheetLink href={`/priorisation?request=${id}`}>
              <ListOrdered aria-hidden />
              {t.objects.request.openPlan}
            </SheetLink>
          </DropdownMenuItem>
        )
      }
    />
  );
}

/**
 * Where the request stands in the backlog: matched with an existing item by the backlog check, or the item René
 * created from one of its stories once the PO approved it (stories come newest first: the latest pushed one).
 */
export function RequestBacklog({ request, t }: { request: RequestDetail; t: Dictionary }) {
  const r = t.objects.request;
  const match = request.backlog_match;
  const pushed = match ? undefined : request.stories.find((story) => story.plane);
  const item = match ?? pushed?.plane;
  if (!item) return <p className="text-sm text-muted-foreground">{r.notInBacklog}</p>;
  return (
    <div className="flex flex-col gap-1 text-sm">
      <p className="flex flex-wrap items-baseline gap-2">
        <span className="text-muted-foreground">{r.inBacklog}</span>
        <PlaneRef item={item} t={t} />
      </p>
      <p className="text-xs text-muted-foreground">{pushed ? r.createdHint(pushed.story_id) : r.inBacklogHint}</p>
    </div>
  );
}

/** The request's stories, each opening in the panel, with its status and its work item once pushed. */
export function RequestStories({ request, t }: { request: RequestDetail; t: Dictionary }) {
  const r = t.objects.request;
  const drafting = useStoryDrafting(request.id) !== null;
  if (request.kind === "bug" && request.stories.length === 0) {
    return <p className="text-sm text-muted-foreground">{r.bugNoStory}</p>;
  }
  if (request.stories.length === 0) {
    return (
      <div className="flex flex-col gap-2">
        <p className="text-sm text-muted-foreground">{r.noStory}</p>
        <DraftStory request={request.id} t={t} className="w-fit" />
        {!drafting && <p className="text-xs text-muted-foreground">{r.draftHint}</p>}
      </div>
    );
  }
  return (
    <ul className="flex flex-col divide-y">
      {drafting && (
        <li className="py-2 first:pt-0">
          <StoryDrafting request={request.id} t={t} className="text-sm" />
        </li>
      )}
      {request.stories.map((story) => (
        <li key={story.story_id} className="flex flex-col gap-1 py-2 first:pt-0 last:pb-0">
          <p className="flex flex-wrap items-center gap-2 text-sm">
            <PanelLink
              to={{ kind: "story", id: story.story_id }}
              className="rounded font-mono font-medium tabular-nums underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <ObjectKey type="story" id={story.story_id} />
            </PanelLink>
            <SignalBadge signal={STORY_SIGNAL[storyState(story)]}>{t.stories.state[storyState(story)]}</SignalBadge>
            {story.plane && <PlaneRef item={story.plane} t={t} className="text-xs" />}
          </p>
          <p className="text-sm text-muted-foreground">
            <AiText lang="fr" po={titleByPo(story)}>
              {story.title}
            </AiText>
          </p>
        </li>
      ))}
    </ul>
  );
}
