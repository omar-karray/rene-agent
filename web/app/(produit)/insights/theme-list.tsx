"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { useLocale } from "@/components/locale";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, type Locale } from "@/lib/i18n/locale";
import { CHANNELS, type BugTriage, type Theme } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiBlock, AiChip, AiText } from "../_components/ai";
import { SeverityBadge, useTriage } from "../_components/bug-triage";
import { ErrorNote } from "../_components/error-note";
import { useFeedbackSheet } from "../_components/feedback-sheet";
import { SIGNAL_TEXT, SignalBadge } from "../_components/status";
import { Num, PageHeader, SectionLabel } from "../_components/text";
import { InjectSignal, InsightsRunPanel, useInsightsRuns, type Fresh } from "./inject-signal";
import { Sparkline } from "./sparkline";
import { SummaryRow, WatchStrip } from "./summary-row";

const SENTIMENT_SIDES = ["negative", "neutral", "positive", "unknown"] as const;

/**
 * Insights (T7.1): the global view on one screen. The summary and « À regarder » first (both ordered and counted
 * by `GET /insights/summary`), then one compact card per theme, largest first: counts, the 8-week sparkline,
 * sentiment and badges. A theme's quotes and its feedback, flagged ones included, open in the side sheet.
 */
export function ThemeList() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const runs = useInsightsRuns();
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PageHeader title={t.screens.insights.label} subtitle={t.themes.subtitle} />
        <InjectSignal runs={runs} t={t} />
      </div>
      <InsightsRunPanel runs={runs} locale={locale} t={t} />
      <InsightsBody locale={locale} t={t} fresh={runs.fresh} />
    </div>
  );
}

function InsightsBody({ locale, t, fresh }: { locale: Locale; t: Dictionary; fresh: Fresh }) {
  const themes = useQuery({ queryKey: ["themes"], queryFn: api.themes });
  const summary = useQuery({ queryKey: ["insights-summary"], queryFn: api.insightsSummary });
  const triage = useTriage();

  if (themes.isPending || summary.isPending) {
    return (
      <div className="flex flex-col gap-6" aria-busy="true">
        <Skeleton className="h-28 w-full rounded-xl" />
        <Skeleton className="h-24 w-full rounded-xl" />
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <Skeleton key={i} className="h-52 rounded-xl" />
          ))}
        </div>
      </div>
    );
  }
  if (themes.isError) return <ErrorNote error={themes.error} />;
  if (themes.data.length === 0) {
    return (
      <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">
        {t.themes.empty}
      </p>
    );
  }
  const byId = new Map(themes.data.map((theme) => [theme.id, theme]));
  const firstNew = themes.data.find((theme) => fresh.created.has(theme.id))?.id;
  return (
    <>
      {summary.isError ? (
        <ErrorNote error={summary.error} />
      ) : (
        <>
          <SummaryRow summary={summary.data} locale={locale} t={t} />
          <WatchStrip watch={summary.data.watch} themes={byId} triage={triage} t={t} />
        </>
      )}
      <section aria-labelledby="insights-themes" className="flex flex-col gap-2">
        <div className="flex items-baseline justify-between gap-2">
          <SectionLabel id="insights-themes">{t.themes.count(themes.data.length)}</SectionLabel>
        </div>
        <ul className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {themes.data.map((theme) => (
            <ThemeCard
              key={theme.id}
              theme={theme}
              bug={theme.feature_request ? triage?.get(theme.feature_request.id) : undefined}
              isNew={fresh.created.has(theme.id)}
              scrollTo={theme.id === firstNew}
              joined={fresh.joined[String(theme.id)] ?? 0}
              t={t}
            />
          ))}
        </ul>
      </section>
    </>
  );
}

function ThemeCard({
  theme,
  bug,
  isNew,
  scrollTo,
  joined,
  t,
}: {
  theme: Theme;
  bug: BugTriage | undefined;
  /** Created by the analysis that just ended (an injected signal's theme): outlined and labelled. */
  isNew: boolean;
  /** The first new card: brought into view once, when the analysis ends. */
  scrollTo: boolean;
  /** Feedback that joined this existing theme in that analysis. */
  joined: number;
  t: Dictionary;
}) {
  const sheet = useFeedbackSheet();
  const ref = useRef<HTMLLIElement>(null);
  useEffect(() => {
    if (scrollTo) ref.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [scrollTo]);
  const request = theme.feature_request;
  const titleId = `theme-${theme.id}`;
  const openList = () =>
    sheet?.open({
      kind: "list",
      title: theme.label,
      description: theme.user_problem,
      filter: { theme: theme.id },
      quotes: theme.quotes,
      by: theme.generated_by,
    });
  return (
    <li
      ref={ref}
      aria-labelledby={titleId}
      className={cn(
        "flex flex-col gap-3 rounded-xl border bg-background p-5 transition-colors hover:border-foreground/20",
        isNew && "border-info-dot ring-2 ring-info-line",
      )}
    >
      <div className="flex items-start justify-between gap-3">
        {/* Written by the model (name_theme), French in both locales: its thin violet rule. */}
        <AiBlock className="flex min-w-0 flex-col gap-1">
          <h3 id={titleId} className="leading-snug font-semibold">
            {theme.label}
          </h3>
          <p className="line-clamp-2 text-sm text-muted-foreground">{theme.user_problem}</p>
        </AiBlock>
        <Sparkline weeks={theme.trend.weeks} spike={theme.trend.spike} label={t.themes.weeks(theme.trend.weeks)} />
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        <AiChip by={theme.generated_by} />
        {isNew && <Badge className="bg-sky-600 text-white">{t.simulate.newTheme}</Badge>}
        {joined > 0 && <Badge variant="secondary">{t.simulate.joined(joined)}</Badge>}
        {theme.trend.spike &&<SignalBadge signal="attention">{t.themes.rising}</SignalBadge>}
        {request?.kind === "bug" ? (
          bug ? (
            <SeverityBadge bug={bug} t={t} />
          ) : (
            <SignalBadge signal="S3">{t.themes.bug}</SignalBadge>
          )
        ) : request?.matched_ref ? (
          <Badge variant="secondary">{t.themes.matched(request.matched_ref)}</Badge>
        ) : request ? (
          <Badge variant="outline">{t.themes.newNeed}</Badge>
        ) : null}
        {theme.flagged.length > 0 && (
          <SignalBadge signal="attention" title={t.themes.flaggedWhy}>
            {t.themes.flaggedCount(theme.flagged.length)}
          </SignalBadge>
        )}
      </div>
      {theme.trend.spike && (
        <p className={`text-xs ${SIGNAL_TEXT.attention}`}>
          {t.themes.risingDetail(theme.trend.recent, theme.trend.previous)}
        </p>
      )}

      <div className="flex flex-col gap-1 text-xs text-muted-foreground">
        <p className="flex flex-wrap gap-x-4">
          <span>
            <Num className="text-sm font-medium text-foreground">{theme.size}</Num> {t.themes.sizeNoun(theme.size)}
          </span>
          <span>
            <Num className="text-sm font-medium text-foreground">{theme.accounts}</Num>{" "}
            {t.themes.accountsNoun(theme.accounts)}
          </span>
        </p>
        <p className="flex flex-wrap gap-x-3">
          {CHANNELS.filter((c) => theme.channels[c]).map((c) => (
            <span key={c}>
              {t.common.channels[c]} <Num className="text-foreground">{theme.channels[c]}</Num>
            </span>
          ))}
        </p>
        <p className="flex flex-wrap gap-x-3">
          <span>{t.themes.sentiment.label}</span>
          {SENTIMENT_SIDES.filter((side) => theme.sentiment[side] > 0).map((side) => (
            <span key={side}>
              <Num className="text-foreground">{theme.sentiment[side]}</Num> {t.themes.sentiment.sides[side]}
            </span>
          ))}
        </p>
      </div>

      <div className="mt-auto flex items-center justify-between gap-3 border-t pt-3">
        <p className="min-w-0 truncate text-xs text-muted-foreground" title={request?.title}>
          {request ? <AiText lang="fr">{request.title}</AiText> : t.themes.noRequest}
        </p>
        <Button variant="outline" size="sm" onClick={openList} aria-haspopup="dialog" className="shrink-0">
          {t.themes.seeAll(theme.size)}
        </Button>
      </div>
    </li>
  );
}
