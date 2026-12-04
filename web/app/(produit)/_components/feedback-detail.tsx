"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, ExternalLink } from "lucide-react";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDateTime, formatEuros, formatNumber, type Locale } from "@/lib/i18n/locale";
import type { FeedbackDetail, RankingItem } from "@/lib/product";
import { rankingKey } from "../priorisation/use-ranking";
import { AiChip, AiText, Computed } from "./ai";
import { useFeedbackSheet } from "./feedback-sheet";
import { SignalBadge } from "./status";
import { Num, SectionLabel } from "./text";

/*
 * One feedback in the side sheet (T7.1), in reading order: the customer's own words first (data, neutral), then how
 * the AI read them (extraction: kind, urgency, sentiment, language, needs, key quote, the suspicious-instruction flag,
 * all violet with the run that wrote them), then where the feedback led: its theme (named by the model), the request
 * it backs (titled by the model) with that request's rank and RICE (computed by code, neutral) and its Impact level
 * (judged by the model), each a link to where it is explained. The account and the source close the sheet.
 */

export const NO_SCOPE = { lens: null, capacity: null }; // the plain ranking, shared with Priorisation's cache

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  );
}

/**
 * A request's place in the ranking: its rank and RICE (code's, neutral, « calculé ») and its Impact level (the
 * model's judgment with its chip, or « fixé par la PO » once she overrode it). Shared by the feedback and the
 * request views of the sheet.
 */
export function RequestScore({ item, locale, t }: { item: RankingItem; locale: Locale; t: Dictionary }) {
  const ft = t.feedback;
  return (
    <dl className="flex flex-wrap gap-x-6 gap-y-2">
      <Fact label={ft.rank}>
        <Num className="font-medium">{ft.rankValue(item.rank)}</Num>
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
          {item.overrides?.impact_level ? (
            <span className="text-xs text-muted-foreground">{t.ai.po}</span>
          ) : (
            <AiChip by={item.generated_by} />
          )}
        </span>
      </Fact>
    </dl>
  );
}

export function FeedbackFacts({ feedback: f, locale, t }: { feedback: FeedbackDetail; locale: Locale; t: Dictionary }) {
  const ft = t.feedback;
  return (
    <div className="flex flex-col gap-7">
      <section aria-labelledby="fb-text" className="flex flex-col gap-2">
        <div className="flex items-baseline justify-between gap-3">
          <SectionLabel id="fb-text">{ft.text}</SectionLabel>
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

      <AiReading f={f} locale={locale} t={t} />
      <Route f={f} locale={locale} t={t} />

      <section aria-labelledby="fb-account" className="flex flex-col gap-2">
        <SectionLabel id="fb-account">{ft.account}</SectionLabel>
        {f.account ? (
          <div className="flex flex-col gap-2 rounded-lg border p-4">
            <p className="font-medium">
              {f.account.name} <Num className="text-xs text-muted-foreground">{f.account.id}</Num>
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

      <section aria-labelledby="fb-source" className="flex flex-col gap-2">
        <SectionLabel id="fb-source">{ft.source}</SectionLabel>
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

/** What extraction read in the text: the model's reading, framed in violet, with the run that wrote it. */
function AiReading({ f, locale, t }: { f: FeedbackDetail; locale: Locale; t: Dictionary }) {
  const ft = t.feedback;
  return (
    <section aria-labelledby="fb-reading" className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-3">
        <SectionLabel id="fb-reading">{ft.reading}</SectionLabel>
        {f.analysed && <AiChip by={f.generated_by} showRun />}
      </div>
      {!f.analysed ? (
        <p className="text-sm text-muted-foreground">{ft.notAnalysed}</p>
      ) : (
        <div className="flex flex-col gap-4 rounded-lg border border-ai/20 bg-ai-muted/40 p-4">
          {f.suspicious_instruction && (
            <div className="flex flex-col gap-1.5 rounded-md border border-warn-dot/50 bg-warn-subtle p-3">
              <SignalBadge signal="attention" className="w-fit">
                {t.themes.flagged}
              </SignalBadge>
              <p className="text-xs text-warn">{t.themes.flaggedWhy}</p>
            </div>
          )}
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
          {f.needs.length > 0 && (
            <div className="flex flex-col gap-1">
              <p className="text-xs text-muted-foreground">{ft.needs}</p>
              <ul className="flex flex-col gap-1 text-sm" lang="fr">
                {f.needs.map((need) => (
                  <li key={need} className="flex gap-2">
                    <span aria-hidden className="mt-2 size-1 shrink-0 rounded-full bg-ai" />
                    {need}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {/* The quote is the customer's words (neutral); the model only chose it. A flagged text has none shown. */}
          {f.key_quote && !f.suspicious_instruction && (
            <div className="flex flex-col gap-1">
              <p className="text-xs text-muted-foreground">{ft.keyQuote}</p>
              <blockquote className="border-l-2 border-foreground/25 pl-3 text-sm italic" lang="fr">
                {f.key_quote}
              </blockquote>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

/** Where the feedback led: its theme and the request it backs, with that request's place in the ranking. */
function Route({ f, locale, t }: { f: FeedbackDetail; locale: Locale; t: Dictionary }) {
  const ft = t.feedback;
  const sheet = useFeedbackSheet();
  const themes = useQuery({ queryKey: ["themes"], queryFn: api.themes, enabled: f.themes.length > 0 });
  const ranking = useQuery({
    queryKey: rankingKey(NO_SCOPE),
    queryFn: () => api.ranking(null, null),
    enabled: f.requests.length > 0,
  });
  const ranked = new Map<number, RankingItem>(ranking.data?.items.map((item) => [item.feature_request_id, item]));
  if (f.themes.length === 0 && f.requests.length === 0) return null;
  return (
    <section aria-labelledby="fb-route" className="flex flex-col gap-2">
      <SectionLabel id="fb-route">{ft.route}</SectionLabel>
      <ul className="flex flex-col divide-y rounded-lg border">
        {f.themes.map((link) => {
          const theme = themes.data?.find((x) => x.id === link.id);
          return (
            <li key={`t${link.id}`} className="flex items-start justify-between gap-3 p-3">
              <div className="flex min-w-0 flex-col gap-0.5">
                <span className="text-xs text-muted-foreground">{ft.theme}</span>
                <button
                  type="button"
                  onClick={() =>
                    sheet?.open({
                      kind: "list",
                      title: link.label,
                      description: theme?.user_problem,
                      filter: { theme: link.id },
                      quotes: theme?.quotes,
                      by: theme?.generated_by,
                    })
                  }
                  aria-label={ft.openTheme(link.label)}
                  className="w-fit rounded text-left text-sm font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  <AiText lang="fr">{link.label}</AiText>
                </button>
              </div>
              {theme && <AiChip by={theme.generated_by} className="mt-4" />}
            </li>
          );
        })}
        {f.requests.map((request) => {
          const item = ranked.get(request.id);
          return (
            <li key={`r${request.id}`} className="flex flex-col gap-2 p-3">
              <div className="flex min-w-0 flex-col gap-0.5">
                <span className="text-xs text-muted-foreground">{ft.request}</span>
                {/* The request opens one level down in this same sheet, « Revenir » comes back here. */}
                <button
                  type="button"
                  onClick={() => sheet?.push({ kind: "request", id: request.id })}
                  aria-label={ft.openRequest(request.title)}
                  className="w-fit rounded text-left text-sm font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  <AiText lang="fr">{request.title}</AiText>
                </button>
              </div>
              {request.kind === "bug" ? (
                <p className="text-xs text-muted-foreground">{ft.bugApart}</p>
              ) : item ? (
                <div className="flex flex-wrap items-end justify-between gap-3">
                  <RequestScore item={item} locale={locale} t={t} />
                  <Link
                    href={`/priorisation?request=${request.id}`}
                    aria-label={ft.openWhyLabel(request.title)}
                    className="inline-flex items-center gap-1 rounded text-sm font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                  >
                    {ft.openWhy}
                    <ArrowUpRight className="size-3.5" aria-hidden />
                  </Link>
                </div>
              ) : ranking.isSuccess ? (
                <p className="text-xs text-muted-foreground">{ft.notRanked}</p>
              ) : null}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
