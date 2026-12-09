"use client";

import { useId, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { GUIDED_READING_KEY } from "@/lib/guided";
import { formatKey } from "@/lib/keys";
import type { Dictionary } from "@/lib/i18n/fr";
import { ObjectKey } from "@/components/object-key";
import { formatDateTime, formatEuros, formatNumber, type Locale } from "@/lib/i18n/locale";
import type { BacklogRef } from "@/lib/flux";
import { useRequestDetail } from "@/lib/objects";
import type { FeatureItem } from "@/lib/plan";
import type { FeedbackDetail, WorkItemLink } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiChip, AiText, Computed } from "./ai";
import { BacklogKey } from "./backlog-key";
import { SeverityBadge } from "./bug-triage";
import { PanelLink } from "./feedback-sheet";
import { CategoryBadge } from "./plan-parts";
import { SignalBadge } from "./status";
import { Num, SectionLabel } from "./text";

/*
 * One feedback, the same view wherever it opens: in the side panel, on every page (on Flux too, over the backlog
 * column). In reading order: the chain it belongs to, the customer's own words (data, neutral), René's reading of
 * them (extraction: a summary line put together by code from the fields, then what it is, what is asked, the key
 * sentence; violet with the run that wrote it), where it led (its theme and its request, each opening in the panel,
 * the request's rank or severity, the backlog items it reaches), the account, the source.
 */


/** Flux's own links from a feedback to the backlog (comments and Intake tickets included), and how to show one. */
export type FluxBacklog = { refs: BacklogRef[]; onShow: (workItemId: string) => void };

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  );
}

/**
 * A feature's place in the plan (TV.1): its position, its MoSCoW category and RICE (code's, neutral, « calculé »)
 * and its Impact level (the model's judgment with its chip, or « fixé par la PO » once she overrode it).
 */
export function RequestScore({ item, locale, t }: { item: FeatureItem; locale: Locale; t: Dictionary }) {
  const ft = t.feedback;
  return (
    <dl className="flex flex-wrap gap-x-6 gap-y-2">
      <Fact label={ft.rank}>
        <span className="flex items-center gap-1.5">
          <Num className="font-medium">{ft.rankValue(item.position)}</Num>
          <CategoryBadge category={item.moscow.category} t={t} />
        </span>
      </Fact>
      <Fact label={ft.rice}>
        <span className="flex items-center gap-1.5">
          <Num className="font-medium">{formatNumber(item.rice, locale, 2)}</Num>
          <Computed />
        </span>
      </Fact>
      <Fact label={ft.impact}>
        <span className="flex items-center gap-1.5">
          {t.ranking.impactLevels[item.impact.level]}
          {item.override?.impact_level ? (
            <span className="text-xs text-muted-foreground">{t.ai.po}</span>
          ) : (
            <AiChip by={item.generated_by} />
          )}
        </span>
      </Fact>
    </dl>
  );
}

export function FeedbackFacts({
  feedback: f,
  backlog,
  locale,
  t,
}: {
  feedback: FeedbackDetail;
  /** Flux's backlog links: shown as its own block, each ref showing the item in the backlog column. */
  backlog?: FluxBacklog;
  locale: Locale;
  t: Dictionary;
}) {
  const ft = t.feedback;
  const ids = useId();
  return (
    <div className="flex flex-col gap-7">
      <section aria-labelledby={`${ids}-text`} className="flex flex-col gap-2">
        <div className="flex items-baseline justify-between gap-3">
          <SectionLabel id={`${ids}-text`}>{ft.text}</SectionLabel>
          <span className="text-xs text-muted-foreground">
            {t.common.channels[f.channel]} · <Num>{formatDateTime(f.received_at, locale) ?? "—"}</Num>
          </span>
        </div>
        {/* The customer's own words, escaped by React, line breaks kept. Read by the PO only. */}
        <p className="rounded-lg border bg-muted/30 p-4 text-sm leading-relaxed whitespace-pre-line" lang="fr">
          {f.text}
        </p>
        {f.truncated && <p className="text-xs text-muted-foreground">{ft.truncated}</p>}
        {f.internal_author && (
          <p className="rounded-lg border border-warn-line bg-warn-subtle/60 px-3 py-2 text-xs text-warn">
            {ft.relayed}
          </p>
        )}
      </section>

      <AiReading f={f} id={`${ids}-reading`} locale={locale} t={t} />
      <Route f={f} id={`${ids}-route`} backlog={backlog} locale={locale} t={t} />

      <section aria-labelledby={`${ids}-account`} className="flex flex-col gap-2">
        <SectionLabel id={`${ids}-account`}>{ft.account}</SectionLabel>
        {f.account ? (
          <div className="flex flex-col gap-2 rounded-lg border p-4">
            <p className="font-medium">
              {f.account.name} <ObjectKey type="account" label={f.account.id} className="text-xs" />
            </p>
            <dl className="grid grid-cols-3 gap-x-6">
              <Fact label={ft.segment}>{t.common.segments[f.account.segment]}</Fact>
              <Fact label={ft.plan}>{f.account.plan}</Fact>
              <Fact label={ft.arr}>
                <Num>{formatEuros(f.account.arr, locale)}</Num>
              </Fact>
            </dl>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">{ft.noAccount}</p>
        )}
      </section>

      <section aria-labelledby={`${ids}-source`} className="flex flex-col gap-2">
        <SectionLabel id={`${ids}-source`}>{ft.source}</SectionLabel>
        {f.source.url ? (
          <a
            href={f.source.url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex w-fit items-center gap-1 text-sm font-medium underline-offset-4 hover:underline"
          >
            {ft.openSource}
            <ExternalLink className="size-3.5" aria-hidden />
          </a>
        ) : (
          <p className="text-xs text-muted-foreground">{ft.sourceUnchecked}</p>
        )}
        <Num className="text-xs break-all text-muted-foreground">{f.source.ref}</Num>
      </section>
    </div>
  );
}

/**
 * What extraction read in the text: René's reading, framed in violet, with the run that wrote it. A summary line on
 * top, put together by code from the reading's own fields (no model call), then three labelled groups: what it is,
 * what is asked, the key sentence. Under it, what the reading is used for.
 */
function AiReading({ f, id, locale, t }: { f: FeedbackDetail; id: string; locale: Locale; t: Dictionary }) {
  const ft = t.feedback;
  const r = ft.readingBlock;
  // René reads this feedback right now in the chat (a guided step): a placeholder until his reading lands.
  const live = useQuery<number | null>({
    queryKey: GUIDED_READING_KEY,
    queryFn: () => null,
    initialData: null,
    staleTime: Infinity,
  });
  if (live.data === f.id) {
    return (
      <section aria-labelledby={id} aria-busy className="flex flex-col gap-2">
        <SectionLabel id={id}>{ft.reading}</SectionLabel>
        <div className="flex flex-col gap-2 rounded-lg border border-ai/20 bg-ai-muted/40 p-4" role="status">
          <p className="animate-pulse text-sm text-ai">{t.flux.guided.reading(formatKey("feedback", f.id))}</p>
          <p className="text-xs text-muted-foreground">{t.flux.guided.readingHint}</p>
          <Skeleton className="h-3 w-3/4 bg-ai/10" />
          <Skeleton className="h-3 w-1/2 bg-ai/10" />
          <Skeleton className="h-3 w-2/3 bg-ai/10" />
        </div>
      </section>
    );
  }
  return (
    <section aria-labelledby={id} className="flex flex-col gap-2 animate-in fade-in-0 duration-500">
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-col gap-0.5">
          <SectionLabel id={id}>{ft.reading}</SectionLabel>
          <p className="text-xs text-muted-foreground">{r.hint}</p>
        </div>
        {f.analysed && <AiChip by={f.generated_by} showRun />}
      </div>
      {!f.analysed ? (
        <p className="text-sm text-muted-foreground">{ft.notAnalysed}</p>
      ) : (
        <>
          <div className="flex flex-col gap-4 rounded-lg border border-ai/20 bg-ai-muted/40 p-4">
            {f.suspicious_instruction && (
              <div className="flex flex-col gap-1.5 rounded-md border border-warn-dot/50 bg-warn-subtle p-3">
                <SignalBadge signal="attention" className="w-fit">
                  {t.themes.flagged}
                </SignalBadge>
                <p className="text-xs text-warn">{t.themes.flaggedWhy}</p>
              </div>
            )}
            <p className="text-sm font-medium">{readingLine(f, t)}</p>
            <ReadingGroup label={r.what}>
              <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-4">
                <Fact label={ft.kind}>{f.kind ? ft.kinds[f.kind] : ft.unknown}</Fact>
                <Fact label={ft.urgency}>{f.urgency ? <Num>{ft.urgencyValue(f.urgency)}</Num> : ft.unknown}</Fact>
                <Fact label={ft.sentiment}>
                  {f.sentiment ? (
                    <>
                      {t.themes.sentiment.sides[f.sentiment.side]}{" "}
                      <Num className="text-muted-foreground">({formatNumber(f.sentiment.value, locale, 2)})</Num>
                    </>
                  ) : (
                    ft.unknown
                  )}
                </Fact>
                <Fact label={ft.language}>{f.language ? <Num>{f.language}</Num> : ft.unknown}</Fact>
              </dl>
            </ReadingGroup>
            <ReadingGroup label={r.asked}>
              {f.needs.length > 0 ? (
                <ul className="flex flex-col gap-1 text-sm" lang="fr">
                  {f.needs.map((need) => (
                    <li key={need} className="flex gap-2">
                      <span aria-hidden className="mt-2 size-1 shrink-0 rounded-full bg-ai" />
                      {need}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted-foreground">{r.nothingAsked}</p>
              )}
            </ReadingGroup>
            {/* The quote is the customer's words (neutral); the model only chose it. A flagged text has none shown. */}
            <ReadingGroup label={r.quote}>
              {f.suspicious_instruction ? (
                <p className="text-sm text-muted-foreground">{r.quoteFlagged}</p>
              ) : f.key_quote ? (
                <blockquote className="border-l-2 border-foreground/25 pl-3 text-sm italic" lang="fr">
                  {f.key_quote}
                </blockquote>
              ) : (
                <p className="text-sm text-muted-foreground">{r.noQuote}</p>
              )}
            </ReadingGroup>
          </div>
          <p className="text-xs text-muted-foreground">{r.use}</p>
        </>
      )}
    </section>
  );
}

function ReadingGroup({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <h3 className="text-xs font-medium text-muted-foreground">{label}</h3>
      {children}
    </div>
  );
}

/**
 * « Demande de fonctionnalité · urgence 2/3 · ton négatif — demande : Export PDF du Gantt complet »: the reading's
 * own fields in one line, put together by code in the order of the groups below; a field left empty is left out.
 */
export function readingLine(f: FeedbackDetail, t: Dictionary): string {
  const r = t.feedback.readingBlock;
  const facts = [
    f.kind ? t.feedback.kinds[f.kind] : null,
    f.urgency ? r.urgency(f.urgency) : null,
    f.sentiment ? r.tone(t.themes.sentiment.sides[f.sentiment.side]) : null,
  ].filter((part): part is string => part !== null);
  const [need, ...more] = f.needs;
  const asks = need ? r.asks(need, more.length) : null;
  return [facts.join(" · "), asks].filter(Boolean).join(" — ") || r.empty;
}

const LINK =
  "w-fit rounded text-sm font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50";

/**
 * Where the feedback led: its themes and the requests it backs (each opening in the panel), each request with its
 * rank or its severity, then the backlog items it reaches. On Flux, the feed's own links (comments and Intake tickets
 * included) show the item in the backlog column; elsewhere, each request says its matched item and its pushed stories.
 */
function Route({
  f,
  id,
  backlog,
  locale,
  t,
}: {
  f: FeedbackDetail;
  id: string;
  backlog: FluxBacklog | undefined;
  locale: Locale;
  t: Dictionary;
}) {
  const ft = t.feedback;
  if (f.themes.length === 0 && f.requests.length === 0 && !backlog) return null;
  return (
    <section aria-labelledby={id} className="flex flex-col gap-2">
      <SectionLabel id={id}>{ft.route}</SectionLabel>
      <ul className="flex flex-col divide-y rounded-lg border">
        {f.themes.map((link) => (
          <li key={`t${link.id}`} className="flex flex-col gap-0.5 p-3">
            <span className="text-xs text-muted-foreground">{ft.theme}</span>
            <PanelLink to={{ kind: "theme", id: link.id }} aria-label={t.objects.panel.openTheme(link.label)} className={LINK}>
              <AiText lang="fr">{link.label}</AiText>
            </PanelLink>
          </li>
        ))}
        {f.requests.map((request) => (
          <RequestRoute key={`r${request.id}`} id={request.id} title={request.title} withBacklog={!backlog} locale={locale} t={t} />
        ))}
        {backlog && <FluxBacklogRefs backlog={backlog} t={t} />}
      </ul>
    </section>
  );
}

function RequestRoute({
  id,
  title,
  withBacklog,
  locale,
  t,
}: {
  id: number;
  title: string;
  withBacklog: boolean;
  locale: Locale;
  t: Dictionary;
}) {
  const ft = t.feedback;
  const detail = useRequestDetail(id);
  const priority = detail.data?.priority;
  const pushed = detail.data?.stories.filter((s) => s.plane !== null) ?? [];
  return (
    <li className="flex flex-col gap-2 p-3">
      <div className="flex min-w-0 flex-col gap-0.5">
        <span className="text-xs text-muted-foreground">{ft.request}</span>
        <PanelLink to={{ kind: "request", id }} aria-label={t.objects.panel.openRequest(title)} className={LINK}>
          <AiText lang="fr">{title}</AiText>
        </PanelLink>
      </div>
      {priority?.state === "triaged" ? (
        <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <SeverityBadge bug={priority.triage} t={t} />
          {priority.lane ? ft.bugLane(priority.lane.position) : ft.bugApart}
        </p>
      ) : priority?.state === "ranked" ? (
        <div className="flex flex-wrap items-end justify-between gap-3">
          <RequestScore item={priority.item} locale={locale} t={t} />
          <PanelLink to={{ kind: "request", id, focus: "why" }} aria-label={ft.openWhyLabel(title)} className={LINK}>
            {ft.openWhy}
          </PanelLink>
        </div>
      ) : priority?.state === "unranked" ? (
        <p className="text-xs text-muted-foreground">{t.objects.request.unranked[priority.reason]}</p>
      ) : null}
      {withBacklog && (detail.data?.backlog_match || pushed.length > 0) && (
        <div className="flex flex-col gap-1 text-xs">
          <span className="text-muted-foreground">{ft.backlog}</span>
          <ul className="flex flex-col gap-1">
            {detail.data?.backlog_match && (
              <li className="flex flex-wrap items-baseline gap-x-2">
                <PlaneRef item={detail.data.backlog_match} t={t} />
                <span className="text-muted-foreground">{ft.via.request}</span>
              </li>
            )}
            {pushed.map((s) => (
              <li key={s.story_id} className="flex flex-wrap items-baseline gap-x-2">
                {s.plane && <PlaneRef item={s.plane} t={t} />}
                <span className="text-muted-foreground">{ft.via.story}</span>
                <PanelLink to={{ kind: "story", id: s.story_id }} className="rounded font-mono underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50">
                  <ObjectKey type="story" id={s.story_id} />
                </PanelLink>
              </li>
            ))}
          </ul>
        </div>
      )}
    </li>
  );
}

/** A work item's reference, linked to its page in Plane once known. */
export function PlaneRef({ item, t, className }: { item: WorkItemLink; t: Dictionary; className?: string }) {
  const label = item.ref ?? t.objects.chain.planeUnknown;
  // A known key: its card on hover, the same chip as everywhere else (backlog-key.tsx).
  if (item.ref) return <BacklogKey refText={item.ref} url={item.url} external className={cn("font-mono", className)} />;
  if (!item.url) return <Num className={className}>{label}</Num>;
  return (
    <a
      href={item.url}
      target="_blank"
      rel="noreferrer"
      aria-label={t.objects.chain.planeOpen(label)}
      className={cn(
        "inline-flex items-center gap-1 rounded font-mono tabular-nums underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50",
        className,
      )}
    >
      {label}
      <ExternalLink className="size-3" aria-hidden />
    </a>
  );
}

/** Flux's backlog links: each ref shows its item in the backlog column, with why the feedback leads there. */
function FluxBacklogRefs({ backlog, t }: { backlog: FluxBacklog; t: Dictionary }) {
  const ft = t.feedback;
  return (
    <li className="flex flex-col gap-1 p-3 text-sm">
      <span className="text-xs text-muted-foreground">{ft.backlog}</span>
      {backlog.refs.length === 0 ? (
        <span className="text-muted-foreground">{ft.noBacklogRef}</span>
      ) : (
        <ul className="flex flex-col gap-1.5">
          {backlog.refs.map((ref) => (
            <li key={ref.id} className="flex flex-wrap items-baseline gap-x-2">
              <button
                type="button"
                onClick={() => backlog.onShow(ref.id)}
                aria-label={ft.showInBacklog(ref.ref ?? ft.unknownRef)}
                title={ft.showInBacklog(ref.ref ?? ft.unknownRef)}
                className="rounded font-mono text-xs underline-offset-4 hover:underline focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
              >
                {ref.ref ?? ft.unknownRef}
              </button>
              {ref.title && <span className="min-w-0 truncate">{ref.title}</span>}
              <span className="text-xs text-muted-foreground">{ref.via.map((v) => ft.via[v]).join(" · ")}</span>
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}
