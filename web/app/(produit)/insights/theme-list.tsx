"use client";

import { useQuery } from "@tanstack/react-query";
import { useT } from "@/components/locale";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { CHANNELS, type BugTriage, type Theme } from "@/lib/product";
import { SeverityBadge, TriageFacts, useTriage } from "../_components/bug-triage";
import { ErrorNote } from "../_components/error-note";

/**
 * Insights, bare (T7.0): the themes, largest first, with their counts, their request and their quotes. A bug request
 * carries its severity from `GET /triage` (TT.4); until that answers, the plain « Bug » badge stands in.
 */
export function ThemeList() {
  const t = useT();
  const themes = useQuery({ queryKey: ["themes"], queryFn: api.themes });
  const triage = useTriage();
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold tracking-tight">{t.screens.insights.label}</h1>
        <p className="text-muted-foreground">{t.themes.subtitle}</p>
      </div>
      {themes.isPending ? (
        <Skeleton className="h-64 w-full rounded-xl" />
      ) : themes.isError ? (
        <ErrorNote error={themes.error} />
      ) : themes.data.length === 0 ? (
        <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">
          {t.themes.empty}
        </p>
      ) : (
        <>
          <p className="text-sm text-muted-foreground">{t.themes.count(themes.data.length)}</p>
          <ul className="grid gap-4 lg:grid-cols-2">
            {themes.data.map((theme) => (
              <ThemeCard
                key={theme.id}
                theme={theme}
                bug={theme.feature_request ? triage?.get(theme.feature_request.id) : undefined}
                t={t}
              />
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

function ThemeCard({ theme, bug, t }: { theme: Theme; bug: BugTriage | undefined; t: Dictionary }) {
  const request = theme.feature_request;
  return (
    <li className="flex flex-col gap-4 rounded-xl border bg-background p-5">
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          {/* Generated content: French in both locales. */}
          <h2 className="text-lg font-semibold" lang="fr">
            {theme.label}
          </h2>
          {theme.trend.spike && <Badge className="bg-amber-600 text-white">{t.themes.rising}</Badge>}
        </div>
        {theme.trend.spike && (
          <p className="text-xs text-amber-700">{t.themes.risingDetail(theme.trend.recent, theme.trend.previous)}</p>
        )}
        <p className="flex flex-wrap gap-x-3 gap-y-1 text-sm text-muted-foreground">
          <span className="font-medium text-foreground">{t.themes.size(theme.size)}</span>
          <span>{t.themes.accounts(theme.accounts)}</span>
          {CHANNELS.filter((c) => theme.channels[c]).map((c) => (
            <span key={c}>
              {t.common.channels[c]} {theme.channels[c]}
            </span>
          ))}
        </p>
      </div>

      <div className="flex flex-col gap-1">
        <h3 className="text-xs font-medium text-muted-foreground uppercase">{t.themes.userProblem}</h3>
        <p className="text-sm" lang="fr">
          {theme.user_problem}
        </p>
      </div>

      <div className="flex flex-col gap-1">
        <h3 className="text-xs font-medium text-muted-foreground uppercase">{t.themes.request}</h3>
        {request ? (
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="font-medium" lang="fr">
              {request.title}
            </span>
            {request.kind === "bug" ? (
              bug ? (
                <SeverityBadge bug={bug} t={t} />
              ) : (
                <Badge variant="destructive">{t.themes.bug}</Badge>
              )
            ) : request.matched_ref ? (
              <Badge variant="secondary">{t.themes.matched(request.matched_ref)}</Badge>
            ) : (
              <Badge variant="outline">{t.themes.newNeed}</Badge>
            )}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">{t.themes.noRequest}</p>
        )}
        {request?.kind === "bug" && bug && <TriageFacts bug={bug} t={t} />}
      </div>

      <div className="flex flex-col gap-2">
        <h3 className="text-xs font-medium text-muted-foreground uppercase">{t.themes.quotes}</h3>
        {theme.quotes.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t.themes.noQuotes}</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {theme.quotes.map((q) => (
              <li key={q.feedback_id} className="border-l-2 pl-3 text-sm">
                <q lang="fr">{q.text}</q>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {t.common.channels[q.channel]}
                  {q.segment && ` · ${t.common.segments[q.segment]}`} · {t.common.feedback(q.feedback_id)}
                </p>
              </li>
            ))}
          </ul>
        )}
      </div>

      {theme.flagged.map((f) => (
        <div key={f.feedback_id} className="flex flex-col gap-2 rounded-lg border border-amber-300 bg-amber-50 p-3">
          <div className="flex flex-wrap items-center gap-2">
            <Badge className="bg-amber-600 text-white">{t.themes.flagged}</Badge>
            <span className="text-xs text-muted-foreground">
              {t.common.channels[f.channel]} · {t.common.feedback(f.feedback_id)}
            </span>
          </div>
          <p className="text-xs text-amber-900">{t.themes.flaggedWhy}</p>
          <details className="text-sm">
            <summary className="cursor-pointer text-xs font-medium">{t.themes.flaggedShow}</summary>
            {/* The customer's own words, read by the PO only: React escapes them, line breaks kept. */}
            <p className="mt-2 whitespace-pre-line" lang="fr">
              {f.text}
            </p>
          </details>
        </div>
      ))}
    </li>
  );
}
