"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import type { Locale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { rankingKey } from "../priorisation/use-ranking";
import { AiChip, AiText } from "./ai";
import { themeView, useFeature, useThemes } from "./catalog";
import { ErrorNote } from "./error-note";
import { NO_SCOPE, RequestScore } from "./feedback-detail";
import { useFeedbackSheet } from "./feedback-sheet";
import { Evidence, Rationale } from "./request-why";
import { Num, SectionLabel } from "./text";

/*
 * A « demande » in the side sheet: a feature request, the need the analysis consolidated from a theme's feedback,
 * the thing Priorisation ranks and that becomes a user story. Opened from a ref in René's answers or from a
 * feedback's « où il a mené », without leaving the page. In reading order: what a demande is (one quiet line), its
 * place in the ranking (rank and RICE computed, Impact judged), the model's explanation, its theme and its evidence
 * (both open in this same sheet, « Revenir » comes back), its backlog match, then the way to Priorisation. Its title
 * and the explanation are the model's (violet); every number is code's.
 */

/** The sheet's title for a request: the model's title, its number, the run that wrote it. */
export function RequestTitle({ id, t }: { id: number; t: Dictionary }) {
  const { feature } = useFeature(id);
  const d = t.feedback.demande;
  return (
    <span className="flex flex-col gap-1.5">
      <span className="flex items-center gap-2 text-xs font-normal text-muted-foreground">
        <RequestTag t={t} />
        <Num>{d.number(id)}</Num>
      </span>
      {feature ? <AiText lang="fr">{feature.title}</AiText> : <span>{t.chat.refs.request(id)}</span>}
    </span>
  );
}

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

export function RequestView({ id, locale, t }: { id: number; locale: Locale; t: Dictionary }) {
  const d = t.feedback.demande;
  const sheet = useFeedbackSheet();
  const { feature, pending } = useFeature(id);
  const ranking = useQuery({ queryKey: rankingKey(NO_SCOPE), queryFn: () => api.ranking(null, null) });
  const themes = useThemes(feature?.theme_id != null);
  if (pending) return <Skeleton className="h-72 w-full rounded-lg" />;
  if (!feature) return <p className="text-sm text-muted-foreground">{d.notFound}</p>;
  const item = ranking.data?.items.find((i) => i.feature_request_id === id) ?? null;
  const theme = themes.data?.find((th) => th.id === feature.theme_id) ?? null;
  return (
    <div className="flex flex-col gap-7">
      <div className="flex flex-col gap-2">
        <p className="text-xs leading-relaxed text-muted-foreground">{d.explain}</p>
        {feature.generated_by !== undefined && <AiChip by={feature.generated_by} className="w-fit" />}
      </div>

      <section aria-labelledby="req-ranking" className="flex flex-col gap-2">
        <SectionLabel id="req-ranking">{d.ranking}</SectionLabel>
        {feature.kind === "bug" ? (
          <p className="text-sm text-muted-foreground">{t.feedback.bugApart}</p>
        ) : ranking.isPending ? (
          <Skeleton className="h-12 w-full rounded-lg" />
        ) : ranking.isError ? (
          <ErrorNote error={ranking.error} />
        ) : item ? (
          <div className="flex flex-col gap-2 rounded-lg border p-3">
            <RequestScore item={item} locale={locale} t={t} />
            <p className="text-[11px] text-muted-foreground">{d.rankHint}</p>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">{t.feedback.notRanked}</p>
        )}
      </section>

      {item && <Rationale item={item} t={t} />}

      {feature.theme_id !== null && (
        <section aria-labelledby="req-theme" className="flex flex-col gap-2">
          <SectionLabel id="req-theme">{d.theme}</SectionLabel>
          {theme ? (
            <button
              type="button"
              onClick={() => sheet?.push(themeView(theme))}
              aria-label={t.feedback.openTheme(theme.label)}
              className="w-fit rounded text-left text-sm font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <AiText lang="fr">{theme.label}</AiText>
            </button>
          ) : (
            <Skeleton className="h-5 w-48" />
          )}
        </section>
      )}

      {item ? (
        <div className="flex flex-col gap-1">
          <Evidence item={item} t={t} />
          <p className="text-xs text-muted-foreground">{d.evidence(feature.evidence_count)}</p>
        </div>
      ) : (
        <section aria-labelledby="req-evidence" className="flex flex-col gap-2">
          <SectionLabel id="req-evidence">{t.ranking.evidence.title}</SectionLabel>
          <p className="text-sm text-muted-foreground">{d.evidenceNone}</p>
        </section>
      )}

      {feature.matched_ref && (
        <section aria-labelledby="req-backlog" className="flex flex-col gap-1">
          <SectionLabel id="req-backlog">{d.backlog}</SectionLabel>
          <p className="flex items-center gap-2 text-sm">
            <Num className="rounded border bg-muted/50 px-1.5 py-0.5 text-xs">{feature.matched_ref}</Num>
            <span className="text-xs text-muted-foreground">{d.backlogHint}</span>
          </p>
        </section>
      )}

      {feature.kind !== "bug" && (
        <div className="flex flex-wrap gap-4 border-t pt-4">
          <Link
            href={`/priorisation?request=${id}`}
            className="inline-flex items-center gap-1 rounded text-sm font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            {d.openRanking}
            <ArrowUpRight className="size-3.5" aria-hidden />
          </Link>
        </div>
      )}
    </div>
  );
}
