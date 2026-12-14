"use client";

import Link from "next/link";
import { useMemo, type ReactNode } from "react";
import { useLocale } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatNumber, type Locale } from "@/lib/i18n/locale";
import { useRequestDetail } from "@/lib/objects";
import { titleByPo } from "@/lib/written-by";
import { placeOf, type FeatureItem } from "@/lib/plan";
import type { RequestDetail } from "@/lib/product";
import { AiBlock, AiChip, Computed } from "../../_components/ai";
import { RequestEditMenu, RequestGone, RequestNeeds } from "../../_components/analysis-edit";
import { SeverityBadge, TriageFacts } from "../../_components/bug-triage";
import { ChainBreadcrumb, requestChain } from "../../_components/chain";
import { ChangeHistory, NamedHeading } from "../../_components/changes";
import { useChatSelection } from "../../_components/chat/chat-context";
import { ErrorNote } from "../../_components/error-note";
import { EvidencePanel } from "../../_components/evidence-panel";
import { PanelLink, usePanelPage, type PanelPage } from "../../_components/feedback-sheet";
import {
  RequestBacklog,
  RequestKindBadge,
  RequestStories,
  RequestTag,
} from "../../_components/request-detail";
import { Num, SectionLabel } from "../../_components/text";
import { IsolatedTag } from "../../_components/request-tags";
import { useStrategy } from "../../priorisation/lens-explainer";
import { usePlan } from "../../priorisation/use-plan";
import { CategoryBadge, FactorChips, MovementChip, NextSprintBadge, PlanFlags } from "../../_components/plan-parts";
import { SprintPinControl } from "../../_components/plan-pin";

/*
 * A request, « Demande » (/demandes/[id], TU.3): the chain's central object, what the ranking orders and what becomes
 * a story. In reading order: the chain it sits in, what it is (its title and description are the model's, violet with
 * the run that wrote them; its kind, a bug's severity, « signal isolé » when no theme carries it), its priority (a
 * feature's rank and RICE factors as the ranking shows them, with « Pourquoi ? » opening the request's side panel at
 * its explanation, under this page's lens; or why it is not ranked; or a bug's severity facts, never a rank), where
 * it stands in the backlog, its stories (each opening in the panel), then every piece of its evidence. All of it from
 * `GET /requests/{id}` and its evidence route: no number is computed here.
 */

export function RequestScreen({ id, lens }: { id: string; lens: string | null }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const requestId = /^\d+$/.test(id) ? Number(id) : null;
  const detail = useRequestDetail(requestId, lens);
  useChatSelection("request", requestId); // René's context: « this request »
  // The panel's rank and « Pourquoi ? » follow this page's lens.
  const panelPage = useMemo<PanelPage>(() => ({ plan: { lens } }), [lens]);
  usePanelPage(panelPage);

  if (requestId === null) {
    return <ErrorNote error={new ApiError(404, `not a request id: ${id}`)} byStatus={{ 404: t.objects.request.notFound }} />;
  }
  if (detail.isPending) {
    return (
      <div className="flex flex-col gap-6" aria-busy>
        <Skeleton className="h-5 w-96" />
        <Skeleton className="h-24 w-full rounded-xl" />
        <Skeleton className="h-64 w-full rounded-xl" />
      </div>
    );
  }
  if (detail.isError) {
    const notFound = <ErrorNote error={detail.error} byStatus={{ 404: t.objects.request.notFound }} />;
    // Merged away or set aside by the PO (ADR-065): the log says what became of it, and « Annuler » brings it back.
    return detail.error instanceof ApiError && detail.error.status === 404 ? <RequestGone id={requestId} fallback={notFound} /> : notFound;
  }
  const request = detail.data;
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-4">
        <ChainBreadcrumb steps={requestChain(request)} current="request" />
        <Header request={request} t={t} />
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="flex flex-col gap-6">
          <Priority request={request} lens={lens} locale={locale} t={t} />
          <RequestNeeds requestId={request.id} needs={request.needs ?? []} t={t} />
        </div>
        <div className="flex flex-col gap-6">
          <Backlog request={request} t={t} />
          <Stories request={request} t={t} />
          <ChangeHistory type="request" id={request.id} />
        </div>
      </div>
      <EvidencePanel requestId={request.id} />
    </div>
  );
}

function Header({ request, t }: { request: RequestDetail; t: Dictionary }) {
  const triaged = request.priority.state === "triaged" ? request.priority.triage : undefined;
  return (
    <header className="flex flex-col gap-3">
      <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <RequestTag t={t} />
        <ObjectKey type="request" id={request.id} />
        <RequestKindBadge kind={request.kind} bug={triaged} t={t} />
        {request.theme === null && <IsolatedTag t={t} />}
        <RequestEditMenu
          request={{ id: request.id, title: request.title, theme_id: request.theme?.id ?? null }}
          t={t}
          className="ml-auto"
        />
      </p>
      {/* Written by the model (write_requests), French in both locales: its thin violet rule. The title is the PO's
          own once she renames it (ADR-063): plain, marked, the generated one beside it. */}
      <NamedHeading type="request" id={request.id} shown={request.title} generated={request.generated_title} byPo={titleByPo(request)}>
        <AiBlock>
          <p className="text-muted-foreground">{request.description}</p>
        </AiBlock>
      </NamedHeading>
      <AiChip by={request.generated_by} showRun className="w-fit" />
    </header>
  );
}

function Card({ title, id, children }: { title: string; id: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="flex flex-col gap-3 rounded-xl border bg-background p-5">
      <SectionLabel id={id}>{title}</SectionLabel>
      {children}
    </section>
  );
}

/**
 * A feature's place in the plan (under this page's lens) and its factors, or why it has none; a bug's severity and its
 * facts, never a rank. « Pourquoi ? » opens the request's panel at its explanation; « Voir dans Priorisation » the plan.
 */
function Priority({ request, lens, locale, t }: { request: RequestDetail; lens: string | null; locale: Locale; t: Dictionary }) {
  const r = t.objects.request;
  const p = request.priority;
  const plan = usePlan(lens);
  const place = placeOf(plan.data, request.id);
  return (
    <Card title={r.priority} id="request-priority">
      {place?.lane === "feature" && plan.data ? (
        <Placed item={place.item} outOf={plan.data.features.length} lens={lens} locale={locale} t={t} />
      ) : p?.state === "triaged" ? (
        <div className="flex flex-col gap-2">
          <p className="flex flex-wrap items-center gap-2 text-sm">
            <SeverityBadge bug={p.triage} t={t} />
            <span className="text-muted-foreground">{t.plan.panel.bugLane(p.triage.severity)}</span>
          </p>
          <TriageFacts bug={p.triage} t={t} />
        </div>
      ) : place?.lane === "unscored" ? (
        <p className="text-sm text-muted-foreground">{t.plan.reasons[place.item.reason]}</p>
      ) : p?.state === "unranked" ? (
        <p className="text-sm text-muted-foreground">{r.unranked[p.reason]}</p>
      ) : plan.isPending ? (
        <Skeleton className="h-24 w-full rounded-lg" />
      ) : (
        <p className="text-sm text-muted-foreground">{t.plan.panel.notInPlan}</p>
      )}
      {plan.isError && <ErrorNote error={plan.error} tone="warn" />}
      <Button asChild variant="link" size="sm" className="w-fit px-0">
        <Link href={`/priorisation?request=${request.id}`}>{r.openPlan}</Link>
      </Button>
    </Card>
  );
}

function Placed({
  item,
  outOf,
  lens,
  locale,
  t,
}: {
  item: FeatureItem;
  outOf: number;
  lens: string | null;
  locale: Locale;
  t: Dictionary;
}) {
  const r = t.objects.request;
  const strategy = useStrategy();
  const lensName = lens ? (strategy.data?.lenses.find((l) => l.id === lens)?.name ?? lens) : null;
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <Num className="text-2xl font-semibold">{t.plan.panel.place(item.position, outOf)}</Num>
          <Num className="text-sm text-muted-foreground">{t.plan.panel.riceRank(item.rice_rank)}</Num>
          <CategoryBadge category={item.moscow.category} t={t} />
          {item.next_sprint && <NextSprintBadge t={t} />}
          <MovementChip item={item} t={t} />
        </p>
        <Button asChild variant="outline" size="sm">
          <PanelLink to={{ kind: "request", id: item.request_id, focus: "why" }} aria-label={t.plan.whyLabel(item.title)}>
            {r.why}
          </PanelLink>
        </Button>
      </div>
      <FactorChips item={item} locale={locale} t={t} />
      <p className="flex flex-wrap items-center gap-2 text-sm">
        <span className="text-muted-foreground">{t.plan.columns.rice}</span>
        <Num className="font-semibold">{formatNumber(item.rice, locale, 2)}</Num>
        <Computed />
        {item.rationale && <AiChip by={item.rationale.generated_by ?? item.generated_by} />}
      </p>
      <p className="text-xs text-muted-foreground">
        {t.plan.panel.placed(t.plan.category[item.moscow.category], t.plan.panel.reasons[item.moscow.reason])} ·{" "}
        {lensName ? r.lens(lensName) : t.plan.lensNone}
      </p>
      <PlanFlags item={item} t={t} />
      <SprintPinControl item={item} lens={lens} locale={locale} t={t} />
    </div>
  );
}

function Backlog({ request, t }: { request: RequestDetail; t: Dictionary }) {
  return (
    <Card title={t.objects.request.backlog} id="request-backlog">
      <RequestBacklog request={request} t={t} />
    </Card>
  );
}

function Stories({ request, t }: { request: RequestDetail; t: Dictionary }) {
  return (
    <Card title={t.objects.request.stories} id="request-stories">
      <RequestStories request={request} t={t} />
    </Card>
  );
}
