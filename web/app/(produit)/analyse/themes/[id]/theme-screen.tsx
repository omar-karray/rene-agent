"use client";

import { useLocale } from "@/components/locale";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { useThemeDetail } from "@/lib/objects";
import { titleByPo } from "@/lib/written-by";
import { AiBlock, AiChip } from "../../../_components/ai";
import { useTriage } from "../../../_components/bug-triage";
import { ChangeHistory, NamedHeading } from "../../../_components/changes";
import { useChatSelection } from "../../../_components/chat/chat-context";
import { ErrorNote } from "../../../_components/error-note";
import { FeedbackList, QuoteList } from "../../../_components/feedback-sheet";
import { SectionLabel } from "../../../_components/text";
import { Flagged, ThemeRequest, UserProblems } from "../../../_components/theme-detail";
import { Sparkline } from "../../sparkline";
import { ThemeBadges, ThemeCounts, triageOf } from "../../theme-list";

/*
 * A theme (/analyse/themes/[id], TU.3; /themes/[id] before TU.7): what the customers say, grouped. In reading order: its name
 * and summary (the model's, violet, with the run that named it), the user problem, its figures as its card on Thèmes
 * shows them (all counted by the API), the requests it led to (one, or two: its feature asks and its bug reports;
 * each opens in the side panel, its evidence is on its page), its quotes, the feedback flagged as instructions to an AI (never quoted here: the whole message opens in the
 * panel), then every feedback of the theme. The side panel shows the same theme condensed (theme-detail.tsx).
 */

export function ThemeScreen({ id }: { id: string }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const themeId = /^\d+$/.test(id) ? Number(id) : null;
  const query = useThemeDetail(themeId);
  const theme = query.data;
  const triage = useTriage();
  useChatSelection("theme", themeId); // René's context: « this theme »

  if (themeId === null) {
    return (
      <ErrorNote error={new ApiError(404, `not a theme id: ${id}`)} byStatus={{ 404: t.objects.theme.notFound }} />
    );
  }
  if (query.isPending) {
    return (
      <div className="flex flex-col gap-6" aria-busy>
        <Skeleton className="h-5 w-96" />
        <Skeleton className="h-24 w-full rounded-xl" />
        <Skeleton className="h-64 w-full rounded-xl" />
      </div>
    );
  }
  if (query.isError || !theme) {
    return <ErrorNote error={query.error ?? new Error("no theme")} byStatus={{ 404: t.objects.theme.notFound }} />;
  }
  const bug = triageOf(theme, triage);
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-4">
        <header className="flex flex-col gap-3">
          <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            <span className="inline-flex h-4 items-center rounded border bg-background px-1 text-[10px] leading-none font-medium tracking-wide uppercase">
              {t.objects.theme.tag}
            </span>
          </p>
          {/* Named by the model (name_themes), French in both locales: its thin violet rule. The label is the PO's
              own once she renames it (ADR-063): plain, marked, the generated one beside it. */}
          <NamedHeading type="theme" id={theme.id} shown={theme.label} generated={theme.generated_label} byPo={titleByPo(theme)}>
            <AiBlock>
              <p className="text-muted-foreground">{theme.summary}</p>
            </AiBlock>
          </NamedHeading>
          <AiChip by={theme.generated_by} showRun className="w-fit" />
        </header>
      </div>

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="flex flex-col gap-6">
          <section aria-labelledby="theme-problem" className="flex flex-col gap-2">
            <SectionLabel id="theme-problem">{t.objects.theme.problem(theme.user_problems.length)}</SectionLabel>
            <UserProblems problems={theme.user_problems} />
          </section>
          <section aria-labelledby="theme-facts" className="flex flex-col gap-3 rounded-xl border bg-background p-5">
            <div className="flex items-start justify-between gap-3">
              <SectionLabel id="theme-facts">{t.objects.theme.facts}</SectionLabel>
              <Sparkline
                weeks={theme.trend.weeks}
                spike={theme.trend.spike}
                label={t.themes.weeks(theme.trend.weeks)}
              />
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              <ThemeBadges theme={theme} bug={bug} t={t} />
            </div>
            <ThemeCounts theme={theme} t={t} />
          </section>
        </div>
        <div className="flex flex-col gap-6">
          <ThemeRequest theme={theme} t={t} />
          <ChangeHistory type="theme" id={theme.id} />
        </div>
      </div>

      {theme.quotes.length > 0 && <QuoteList quotes={theme.quotes} t={t} />}
      {theme.flagged.length > 0 && <Flagged flagged={theme.flagged} t={t} />}
      <FeedbackList filter={{ theme: theme.id }} locale={locale} t={t} />
    </div>
  );
}
