"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";
import { Sparkles } from "lucide-react";
import { useLocale } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, type Locale } from "@/lib/i18n/locale";
import { useRequestDetail } from "@/lib/objects";
import type {
  BugTriage,
  CustomerRequest,
  RankingItem,
  RequestDetail,
  RequestKind,
  StoryStatus,
} from "@/lib/product";
import { cn } from "@/lib/utils";
import { IsolatedTag } from "../priorisation/framework-tabs";
import { useRanking } from "../priorisation/use-ranking";
import { AiBlock, AiChip, AiText } from "./ai";
import { SeverityBadge, TriageFacts } from "./bug-triage";
import { useCreatedItem } from "./catalog";
import { ChainBreadcrumb, requestChain } from "./chain";
import { ErrorNote } from "./error-note";
import { EvidencePreview } from "./evidence-panel";
import { NO_SCOPE, PlaneRef } from "./feedback-detail";
import { PanelLink, usePanelPageContext } from "./feedback-sheet";
import { Evidence, Factors, Formula, PoDecision, Rationale } from "./request-why";
import { SignalBadge, type Signal } from "./status";
import { Num, SectionLabel } from "./text";

/*
 * A « demande » in the side panel (TU.6): a feature request, what the Priorisation page ranks and what becomes a user
 * story, condensed from its page (/demandes/[id]). In reading order: the chain it sits in, what it is (its title and
 * description are the model's, violet with the run that wrote them; a bug's severity, « signal isolé »), its
 * priority (a feature's rank and RICE formula, all computed; or why it is not ranked; or a bug's severity facts),
 * « Pourquoi ce rang ? » (the factors, the model's explanation, the ids it cited, the PO's MoSCoW ceiling and note),
 * where it stands in the backlog, its stories, then its five newest pieces of evidence and a link to all of them on
 * its page. On Priorisation, the rank follows the lens and trial capacity the page shows (`usePanelPage`).
 */

const STORY_SIGNAL: Record<StoryStatus, Signal> = { draft: "neutral", approved: "ok", pushed: "ok", rejected: "neutral" };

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
 * feature in a neutral outline, a bug by its severity once triaged (`GET /triage`), else plain « Bug ».
 */
export function RequestKindBadge({ kind, bug, t }: { kind: RequestKind; bug?: BugTriage; t: Dictionary }) {
  if (kind === "bug") {
    return bug ? <SeverityBadge bug={bug} t={t} /> : <SignalBadge signal="S3">{t.catalogue.bug}</SignalBadge>;
  }
  return (
    <Badge variant="outline" className="font-normal text-muted-foreground">
      {t.catalogue.feature}
    </Badge>
  );
}

/**
 * Where a request stands in the Plane backlog, as its theme's badges say it (TU.6's rule): matched with an item by
 * the backlog check, created there by an approved story, or not yet there.
 */
export function RequestBacklogState({ request, t }: { request: CustomerRequest; t: Dictionary }) {
  const created = useCreatedItem(request);
  if (request.matched_ref) return <span>{t.catalogue.inBacklog(request.matched_ref)}</span>;
  if (created) {
    return (
      <span title={t.objects.request.createdHint(created.story)}>
        {created.ref ? t.catalogue.inBacklog(created.ref) : t.themes.createdNoRef(created.story)}
      </span>
    );
  }
  return <span className="text-muted-foreground">{t.themes.newNeed}</span>;
}

export function RequestPanel({ id, focus }: { id: number; focus: "why" | null }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const page = usePanelPageContext();
  const scope = page?.ranking?.scope ?? NO_SCOPE;
  const detail = useRequestDetail(id, scope.lens);
  // On Priorisation, the ranking under the page's lens and trial capacity (already in the cache): an override made in
  // the panel lands there first. Elsewhere, the request's own priority.
  const scoped = useRanking(scope, page?.ranking !== undefined);
  const why = useRef<HTMLElement>(null);
  const ready = detail.isSuccess;
  useEffect(() => {
    if (ready && focus === "why") why.current?.scrollIntoView({ block: "start" });
  }, [ready, focus]);

  if (detail.isPending) return <Skeleton className="h-96 w-full rounded-lg" />;
  if (detail.isError) return <ErrorNote error={detail.error} byStatus={{ 404: t.objects.request.notFound }} />;
  const request = detail.data;
  const priority = request.priority;
  const item =
    scoped.data?.items.find((i) => i.request_id === id) ??
    (priority.state === "ranked" ? priority.item : undefined);
  return (
    <div className="flex flex-col gap-7">
      <div className="flex flex-col gap-4">
        <ChainBreadcrumb steps={requestChain(request)} current="request" />
        <RequestHeading request={request} t={t} />
      </div>

      <section aria-labelledby="panel-priority" className="flex flex-col gap-2">
        <SectionLabel id="panel-priority">{t.objects.request.priority}</SectionLabel>
        {item ? (
          <RankFacts item={item} outOf={scoped.data?.items.length ?? (priority.state === "ranked" ? priority.out_of : null)} locale={locale} t={t} />
        ) : priority.state === "triaged" ? (
          // Its severity badge is in the heading: here, why it has no rank and the facts behind the severity.
          <div className="flex flex-col gap-2 rounded-lg border p-3">
            <p className="text-sm text-muted-foreground">{t.objects.request.bug}</p>
            <TriageFacts bug={priority.triage} t={t} />
          </div>
        ) : priority.state === "unranked" ? (
          <p className="text-sm text-muted-foreground">{t.objects.request.unranked[priority.reason]}</p>
        ) : null}
        <BugsAside request={request} t={t} />
      </section>

      {item && (
        // « Pourquoi ce rang ? »: the model's explanation first (where « Pourquoi ? » lands), then the factors.
        <section ref={why} aria-label={t.feedback.openWhy} className="flex scroll-mt-4 flex-col gap-5">
          <Rationale item={item} t={t} />
          <Factors item={item} locale={locale} t={t} />
          <Evidence item={item} t={t} />
          <PoDecision key={JSON.stringify(item.overrides)} item={item} scope={scope} onMoved={page?.ranking?.onMoved} t={t} />
        </section>
      )}

      <section aria-labelledby="panel-backlog" className="flex flex-col gap-2">
        <SectionLabel id="panel-backlog">{t.objects.request.backlog}</SectionLabel>
        <RequestBacklog request={request} t={t} />
      </section>

      <section aria-labelledby="panel-stories" className="flex flex-col gap-2">
        <SectionLabel id="panel-stories">{t.objects.request.stories}</SectionLabel>
        <RequestStories request={request} t={t} />
      </section>

      <EvidencePreview requestId={request.id} title={request.title} />
    </div>
  );
}

/** The request's kind tags, then its description (the model's; the title is the panel's), with the run that wrote them. */
function RequestHeading({ request, t }: { request: RequestDetail; t: Dictionary }) {
  const triaged = request.priority.state === "triaged" ? request.priority.triage : null;
  const tags = triaged || request.kind === "bug" || request.theme === null;
  return (
    <header className="flex flex-col gap-2">
      {tags && (
        <p className="flex flex-wrap items-center gap-2 text-xs">
          {triaged ? (
            <SeverityBadge bug={triaged} t={t} />
          ) : (
            request.kind === "bug" && <SignalBadge signal="S3">{t.objects.request.bugKind}</SignalBadge>
          )}
          {request.theme === null && <IsolatedTag t={t} />}
        </p>
      )}
      {/* Written by the model (write_requests), French in both locales; the title is the panel's title. */}
      <AiBlock>
        <p className="text-sm text-muted-foreground">{request.description}</p>
      </AiBlock>
      <AiChip by={request.generated_by} showRun className="w-fit" />
    </header>
  );
}

/** A ranked request's rank, MoSCoW and RICE formula: all computed, Impact excepted (the model's, violet). */
function RankFacts({
  item,
  outOf,
  locale,
  t,
}: {
  item: RankingItem;
  outOf: number | null;
  locale: Locale;
  t: Dictionary;
}) {
  const r = t.objects.request;
  return (
    <div className="flex flex-col gap-3 rounded-lg border p-3">
      <p className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <Num className="text-xl font-semibold">{outOf ? r.rank(item.rank, outOf) : t.feedback.rankValue(item.rank)}</Num>
        <span className="text-sm">
          <span className="text-muted-foreground">{t.ranking.columns.moscow} </span>
          <span className="font-medium">{t.ranking.moscow[item.moscow.category]}</span>
        </span>
      </p>
      <Formula item={item} locale={locale} t={t} />
      {item.flags.length > 0 && (
        <p className="flex flex-wrap gap-1">
          {item.flags.map((f) => (
            <SignalBadge
              key={f}
              signal={f === "single_account_pressure" || f === "suspicious_evidence_excluded" ? "attention" : "neutral"}
            >
              {t.ranking.flags[f] ?? f}
            </SignalBadge>
          ))}
        </p>
      )}
    </div>
  );
}

/**
 * Where the request stands in the backlog: matched with an existing item by the backlog check, or the item René
 * created from one of its stories once the PO approved it (stories come newest first: the latest pushed one).
 */
/**
 * The bug reports a feature request keeps (TU.8): its theme's bug reports came from fewer accounts than the line in
 * strategy.yaml, so no bug request was made and they stay here as evidence, out of the RICE score. Code's counts.
 */
export function BugsAside({ request, t }: { request: RequestDetail; t: Dictionary }) {
  const aside = request.bugs_aside;
  if (!aside) return null;
  return (
    <p className="text-sm text-muted-foreground">
      {t.objects.request.bugsAside(aside.reports, aside.accounts, aside.min_accounts)}
    </p>
  );
}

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
  if (request.kind === "bug" && request.stories.length === 0) {
    return <p className="text-sm text-muted-foreground">{r.bugNoStory}</p>;
  }
  if (request.stories.length === 0) {
    return (
      <div className="flex flex-col gap-2">
        <p className="text-sm text-muted-foreground">{r.noStory}</p>
        {/* No write here: Stories opens with this request picked, the PO launches the draft there. */}
        <Button asChild size="sm" className="w-fit">
          <Link href={`/stories?draft=${request.id}`}>
            <Sparkles aria-hidden />
            {r.draft}
          </Link>
        </Button>
        <p className="text-xs text-muted-foreground">{r.draftHint}</p>
      </div>
    );
  }
  return (
    <ul className="flex flex-col divide-y">
      {request.stories.map((story) => (
        <li key={story.story_id} className="flex flex-col gap-1 py-2 first:pt-0 last:pb-0">
          <p className="flex flex-wrap items-center gap-2 text-sm">
            <PanelLink
              to={{ kind: "story", id: story.story_id }}
              className="rounded font-mono font-medium tabular-nums underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <ObjectKey type="story" id={story.story_id} />
            </PanelLink>
            <SignalBadge signal={STORY_SIGNAL[story.status]}>{t.stories.statusShort[story.status]}</SignalBadge>
            {story.plane && <PlaneRef item={story.plane} t={t} className="text-xs" />}
          </p>
          <p className="text-sm text-muted-foreground">
            <AiText lang="fr">{story.title}</AiText>
          </p>
        </li>
      ))}
    </ul>
  );
}
