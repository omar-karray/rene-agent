"use client";

import { useEffect, useId, useRef } from "react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { useThemeDetail } from "@/lib/objects";
import type { Quote, Theme } from "@/lib/product";
import { cn } from "@/lib/utils";
import { Sparkline } from "../analyse/sparkline";
import { ThemeBadges, ThemeCounts, triageOf } from "../analyse/theme-list";
import { AiBlock, AiChip } from "./ai";
import { RequestEditMenu } from "./analysis-edit";
import { useTriage } from "./bug-triage";
import { useRequests } from "./catalog";
import { ChangeHistory } from "./changes";
import { ErrorNote } from "./error-note";
import { EvidenceLink } from "./evidence-panel";
import { FeedbackList, FeedbackRef, QuoteList, useOpenPanel } from "./feedback-sheet";
import { PanelChip } from "./object-chip";
import { RequestBacklogState, RequestKindBadge } from "./request-detail";
import { SignalBadge } from "./status";
import { SectionLabel } from "./text";

/*
 * A theme in the side panel (TU.6), condensed from its page (/analyse/themes/[id]): what the customers say, grouped by code
 * and named by René. In reading order: its name and summary (the model's, violet, with the
 * run that named it), the user problem, its figures (all counted by the API), the requests it led to (each opening in
 * the panel), its quotes, the feedback flagged as instructions to an AI, then every feedback of the theme. The pieces
 * shared with the page (its request, its flagged feedback) live here.
 */

export function ThemePanel({ id, focus }: { id: number; focus: "feedback" | null }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const query = useThemeDetail(id);
  const theme = query.data;
  const triage = useTriage();
  const list = useRef<HTMLDivElement>(null);
  const ready = query.isSuccess;
  useEffect(() => {
    if (ready && focus === "feedback") list.current?.scrollIntoView({ block: "start" });
  }, [ready, focus]);

  if (query.isPending) return <Skeleton className="h-96 w-full rounded-lg" />;
  if (query.isError || !theme) {
    return <ErrorNote error={query.error ?? new Error("no theme")} byStatus={{ 404: t.objects.theme.notFound }} />;
  }
  const bug = triageOf(theme, triage);
  return (
    <div className="flex flex-col gap-7">
      <div className="flex flex-col gap-4">
        <header className="flex flex-col gap-2">
          {/* Named and summarised by the model (name_themes), French in both locales; the name is the panel's title. */}
          <AiBlock>
            <p className="text-sm text-muted-foreground">{theme.summary}</p>
          </AiBlock>
          <AiChip by={theme.generated_by} showRun className="w-fit" />
        </header>
      </div>

      <section aria-labelledby="panel-theme-problem" className="flex flex-col gap-2">
        <SectionLabel id="panel-theme-problem">{t.objects.theme.problem(theme.user_problems.length)}</SectionLabel>
        <UserProblems problems={theme.user_problems} className="text-sm" />
      </section>

      <section aria-labelledby="panel-theme-facts" className="flex flex-col gap-3 rounded-lg border p-4">
        <div className="flex items-start justify-between gap-3">
          <SectionLabel id="panel-theme-facts">{t.objects.theme.facts}</SectionLabel>
          <Sparkline weeks={theme.trend.weeks} spike={theme.trend.spike} label={t.themes.weeks(theme.trend.weeks)} />
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <ThemeBadges theme={theme} bug={bug} t={t} />
        </div>
        <ThemeCounts theme={theme} t={t} />
      </section>

      <ThemeRequest theme={theme} t={t} framed={false} />
      {theme.quotes.length > 0 && <QuoteList quotes={theme.quotes} t={t} />}
      {theme.flagged.length > 0 && <Flagged flagged={theme.flagged} t={t} />}
      <div ref={list} className="scroll-mt-4">
        <FeedbackList filter={{ theme: theme.id }} locale={locale} t={t} id="panel-theme-feedback" />
      </div>
      <ChangeHistory type="theme" id={theme.id} framed={false} />
    </div>
  );
}

/**
 * The requests the theme led to (TU.8: its feature asks, and its bug reports from enough accounts, feature first), one
 * row each (TU.9): the request's chip (it opens in the panel; its card on hover), its kind (a bug by its severity),
 * where it stands in the backlog, and « n retours à l'appui », its evidence in the panel. The counts and the backlog
 * state are the catalogue's (`GET /requests`).
 */
export function ThemeRequest({
  theme,
  t,
  framed = true,
}: {
  theme: Theme;
  t: Dictionary;
  /** On the theme's page, a card; in the panel, a plain section. */
  framed?: boolean;
}) {
  const catalogue = useRequests(theme.requests.length > 0);
  const triage = useTriage();
  const rows = new Map(catalogue.data?.map((r) => [r.id, r]));
  return (
    <section
      aria-labelledby={`theme-request-${theme.id}`}
      className={framed ? "flex flex-col gap-3 rounded-xl border bg-background p-5" : "flex flex-col gap-2"}
    >
      <SectionLabel id={`theme-request-${theme.id}`}>{t.objects.theme.request(theme.requests.length)}</SectionLabel>
      {theme.requests.length > 0 ? (
        <ul className="flex flex-col divide-y">
          {theme.requests.map((request) => {
            const row = rows.get(request.id);
            return (
              <li key={request.id} className="flex flex-wrap items-center gap-x-2 gap-y-1.5 py-2 first:pt-0 last:pb-0">
                <PanelChip type="request" id={request.id} fallback={request.title} className="max-w-full" />
                <RequestKindBadge kind={request.kind} bug={triage?.get(request.id)} t={t} />
                {row && (
                  <>
                    <span className="text-xs">
                      <RequestBacklogState request={row} t={t} />
                    </span>
                    <EvidenceLink
                      requestId={request.id}
                      count={row.evidence_count}
                      title={request.title}
                      className="ml-auto text-xs"
                    />
                  </>
                )}
                {/* Merge, move to another theme, « Pas une demande » (ADR-065), without leaving the theme. */}
                <RequestEditMenu
                  request={{ id: request.id, title: request.title, theme_id: theme.id }}
                  t={t}
                  className={cn("h-6", !row && "ml-auto")}
                />
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="text-sm text-muted-foreground">{t.themes.noRequest}</p>
      )}
    </section>
  );
}

/**
 * « Retour signalé »: members whose words were addressed to an AI (signal #7). Counted in the theme's size, never in a
 * score, never quoted here: « Voir le message » opens the whole message in the panel, as data.
 */
/**
 * A theme's user problems (1 to 4, analysis v2), as the model wrote them: one problem is a sentence, several are a
 * list in the model's order. French in both locales, violet: the model's words.
 */
export function UserProblems({ problems, className }: { problems: readonly string[]; className?: string }) {
  return (
    <AiBlock>
      {problems.length === 1 ? (
        <p className={cn("leading-relaxed", className)}>{problems[0]}</p>
      ) : (
        <ul
          className={cn("flex list-disc flex-col gap-1.5 pl-5 leading-relaxed marker:text-muted-foreground", className)}
        >
          {problems.map((problem, i) => (
            <li key={i}>{problem}</li>
          ))}
        </ul>
      )}
    </AiBlock>
  );
}

export function Flagged({ flagged, t }: { flagged: readonly Quote[]; t: Dictionary }) {
  const openPanel = useOpenPanel();
  const id = useId(); // the theme's page and its panel can be on screen together
  return (
    <section aria-labelledby={id} className="flex flex-col gap-2">
      <SectionLabel id={id}>{t.objects.theme.flagged}</SectionLabel>
      <p className="max-w-4xl text-sm text-muted-foreground">{t.themes.flaggedWhy}</p>
      <ul className="flex flex-col divide-y rounded-xl border border-warn-line bg-background">
        {flagged.map((q) => (
          <li key={q.feedback_id} className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3 text-sm">
            <SignalBadge signal="attention">{t.themes.flagged}</SignalBadge>
            <FeedbackRef id={q.feedback_id} />
            <span className="text-xs text-muted-foreground">
              {t.common.channels[q.channel]}
              {q.segment && ` · ${t.common.segments[q.segment]}`}
            </span>
            <Button
              variant="outline"
              size="sm"
              className="ml-auto"
              aria-haspopup="dialog"
              data-panel-trigger=""
              onClick={() => openPanel?.({ kind: "feedback", id: q.feedback_id })}
            >
              {t.objects.theme.flaggedShow}
            </Button>
          </li>
        ))}
      </ul>
    </section>
  );
}
