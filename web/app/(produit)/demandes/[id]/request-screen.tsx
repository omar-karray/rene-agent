"use client";

import { useMemo, type ReactNode } from "react";
import { useLocale } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatNumber, type Locale } from "@/lib/i18n/locale";
import { useRequestDetail } from "@/lib/objects";
import type { RankingItem, RequestDetail } from "@/lib/product";
import { AiBlock, AiChip, AiText, Computed } from "../../_components/ai";
import { SeverityBadge, TriageFacts } from "../../_components/bug-triage";
import { ChainBreadcrumb, requestChain } from "../../_components/chain";
import { ChangeHistory, NamedHeading } from "../../_components/changes";
import { useChatSelection } from "../../_components/chat/chat-context";
import { ErrorNote } from "../../_components/error-note";
import { EvidencePanel } from "../../_components/evidence-panel";
import { PanelLink, usePanelPage, type PanelPage } from "../../_components/feedback-sheet";
import { BugsAside, RequestBacklog, RequestStories, RequestTag } from "../../_components/request-detail";
import { SignalBadge } from "../../_components/status";
import { Num, SectionLabel } from "../../_components/text";
import { IsolatedTag } from "../../priorisation/framework-tabs";
import { useStrategy } from "../../priorisation/lens-explainer";

/*
 * A request, « Demande » (/demandes/[id], TU.3): the chain's central object, what the ranking orders and what becomes
 * a story. In reading order: the chain it sits in, what it is (its title and description are the model's, violet with
 * the run that wrote them; its kind, a bug's severity, « signal isolé » when no theme carries it), its priority (a
 * feature's rank and RICE factors as the ranking shows them, with « Pourquoi ? » opening the request's side panel at
 * its explanation, under this page's lens; or why it is not ranked; or a bug's severity facts, never a rank), where
 * it stands in the backlog, its stories (each opening in the panel), then every piece of its evidence. All of it from
 * `GET /requests/{id}` and its evidence route: no number is computed here.
 */

const IGNORE_MOVES = () => undefined; // no table here to highlight

export function RequestScreen({ id, lens }: { id: string; lens: string | null }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const requestId = /^\d+$/.test(id) ? Number(id) : null;
  const detail = useRequestDetail(requestId, lens);
  useChatSelection("request", requestId); // René's context: « this request »
  // The panel's rank and « Pourquoi ? » follow this page's lens.
  const panelPage = useMemo<PanelPage>(() => ({ ranking: { scope: { lens, capacity: null }, onMoved: IGNORE_MOVES } }), [lens]);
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
  if (detail.isError) return <ErrorNote error={detail.error} byStatus={{ 404: t.objects.request.notFound }} />;
  const request = detail.data;
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-4">
        <ChainBreadcrumb steps={requestChain(request)} current="request" />
        <Header request={request} t={t} />
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <Priority request={request} locale={locale} t={t} />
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
  const r = t.objects.request;
  const triaged = request.priority.state === "triaged" ? request.priority.triage : null;
  return (
    <header className="flex flex-col gap-3">
      <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <RequestTag t={t} />
        <ObjectKey type="request" id={request.id} />
        {triaged ? (
          <SeverityBadge bug={triaged} t={t} />
        ) : (
          request.kind === "bug" && <SignalBadge signal="S3">{r.bugKind}</SignalBadge>
        )}
        {request.theme === null && <IsolatedTag t={t} />}
      </p>
      {/* Written by the model (write_requests), French in both locales: its thin violet rule. The title is the PO's
          own once she renames it (ADR-063): plain, marked, the generated one beside it. */}
      <NamedHeading type="request" id={request.id} shown={request.title} generated={request.generated_title}>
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

function Fact({ label, children }: { label: ReactNode; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  );
}

/** A feature's rank and factors, or why it has none; a bug's severity and its facts, never a rank. */
function Priority({ request, locale, t }: { request: RequestDetail; locale: Locale; t: Dictionary }) {
  const r = t.objects.request;
  const p = request.priority;
  return (
    <Card title={r.priority} id="request-priority">
      {p.state === "ranked" ? (
        <Ranked item={p.item} outOf={p.out_of} lens={p.lens} locale={locale} t={t} />
      ) : p.state === "unranked" ? (
        <p className="text-sm text-muted-foreground">{r.unranked[p.reason]}</p>
      ) : (
        <div className="flex flex-col gap-2">
          <p className="flex flex-wrap items-center gap-2 text-sm">
            <SeverityBadge bug={p.triage} t={t} />
            <span className="text-muted-foreground">{r.bug}</span>
          </p>
          <TriageFacts bug={p.triage} t={t} />
        </div>
      )}
      <BugsAside request={request} t={t} />
    </Card>
  );
}

function Ranked({
  item,
  outOf,
  lens,
  locale,
  t,
}: {
  item: RankingItem;
  outOf: number;
  lens: string | null;
  locale: Locale;
  t: Dictionary;
}) {
  const r = t.objects.request;
  const c = t.ranking.columns;
  const n = (value: number, digits = 1) => formatNumber(value, locale, digits);
  const strategy = useStrategy();
  const lensName = lens ? (strategy.data?.lenses.find((l) => l.id === lens)?.name ?? lens) : null;
  const po = item.overrides;
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <p className="text-2xl font-semibold">
          <Num>{r.rank(item.rank, outOf)}</Num>
        </p>
        <Button asChild variant="outline" size="sm">
          <PanelLink to={{ kind: "request", id: item.request_id, focus: "why" }} aria-label={r.whyLabel(item.title)}>
            {r.why}
          </PanelLink>
        </Button>
      </div>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3 xl:grid-cols-6">
        <Fact label={c.reach}>
          <Num>{n(item.reach.value)}</Num>
        </Fact>
        <Fact label={<AiText>{c.impact}</AiText>}>
          <span className="flex flex-wrap items-center gap-1.5">
            {t.ranking.impactLevels[item.impact.level]}
            {po?.impact_level ? (
              <span className="text-xs text-muted-foreground">{t.ai.po}</span>
            ) : (
              <AiChip by={item.generated_by} />
            )}
          </span>
        </Fact>
        <Fact label={c.confidence}>
          <Num>{n(item.confidence.value, 2)}</Num>
        </Fact>
        <Fact label={c.effort}>
          <Num>{n(item.effort.points)}</Num>
          {po?.effort_points != null && <span className="ml-1.5 text-xs text-muted-foreground">{t.ai.po}</span>}
        </Fact>
        <Fact label={c.rice}>
          <span className="flex items-center gap-1.5">
            <Num className="font-semibold">{n(item.rice, 2)}</Num>
            <Computed />
          </span>
        </Fact>
        <Fact label={c.moscow}>
          <span className="whitespace-nowrap">
            {item.moscow.proposed !== item.moscow.category && (
              <span className={po?.moscow ? "text-muted-foreground" : "text-ai/80"} title={po?.moscow ? undefined : t.ai.written}>
                {t.ranking.moscow[item.moscow.proposed]} →{" "}
              </span>
            )}
            <span className="font-medium">{t.ranking.moscow[item.moscow.category]}</span>
          </span>
        </Fact>
      </dl>
      <p className="text-xs text-muted-foreground">
        {t.ranking.moscowReasons[item.moscow.reason]} · {lensName ? r.lens(lensName) : r.lensNone}
      </p>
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
