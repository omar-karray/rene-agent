"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useLocale } from "@/components/locale";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { DASHBOARD_LINKS } from "@/lib/dashboard";
import { homeApi, type News } from "@/lib/home";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDate } from "@/lib/i18n/locale";
import { useStories } from "@/lib/objects";
import { cn } from "@/lib/utils";
import { useRequests } from "../_components/catalog";
import { ErrorNote } from "../_components/error-note";
import { Num, PageHeader } from "../_components/text";
import { BugsBlock, RisingBlock, StoriesBlock } from "./blocks";
import { WhoSpeaks } from "./who-speaks";

/**
 * The Tableau de bord (/): « what changed, and what needs me? ». In reading order: the header with the window since
 * the last visit; four quiet figures, each a link to its screen; then one block per object type, never mixed, each
 * with its count and « Voir tout »: « Bugs à traiter » on the left, « Thèmes en hausse » and « Stories à relire » on
 * the right; « Qui parle » across. A number shown in a block is not repeated in the
 * figures. Every number is the API's (`GET /home/since`, `/insights/summary`, `/requests`, `/stories`, `/themes`),
 * shown as given: no model is called to draw this page.
 */
export function Dashboard() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const news = useQuery({ queryKey: ["home-since"], queryFn: homeApi.since });
  const since = formatDate(news.data?.since ?? null, locale);
  const until = formatDate(news.data?.until ?? null, locale);
  return (
    <div className="flex flex-col gap-6">
      <PageHeader eyebrow={t.dashboard.tagline} title={t.screens.accueil.title} subtitle={t.screens.accueil.subtitle}>
        <p title={t.dashboard.windowHint}>
          {t.dashboard.window}
          {since && until && (
            <>
              {" · "}
              <span className="font-medium text-foreground">{t.dashboard.windowDates(since, until)}</span>
            </>
          )}
        </p>
      </PageHeader>

      {news.isError ? (
        <ErrorNote error={news.error} />
      ) : (
        <>
          <Figures news={news.data} t={t} />
          <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
            <BugsBlock bugs={news.data?.bugs} t={t} />
            <div className="flex min-w-0 flex-col gap-4">
              <RisingBlock t={t} />
              <StoriesBlock t={t} />
            </div>
          </div>
          <WhoSpeaks arrivals={news.data?.arrivals} t={t} />
        </>
      )}
    </div>
  );
}

// ── The figures ─────────────────────────────────────────────────────────────────────────────────────

/**
 * Four quiet figures in one strip: the new feedback of the window, then the size of each catalogue with one fact the
 * blocks below do not show (new themes, ranked requests, stories in Plane). Bugs have no figure: their block says it.
 */
function Figures({ news, t }: { news: News | undefined; t: Dictionary }) {
  const d = t.dashboard.figures;
  const summary = useQuery({ queryKey: ["insights-summary"], queryFn: api.insightsSummary });
  const requests = useRequests();
  const stories = useStories();
  const arrivals = news?.arrivals;
  const runs = news?.last_runs;
  return (
    <section aria-label={d.label}>
      <ul className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border bg-border lg:grid-cols-4">
        <Figure href={DASHBOARD_LINKS.feedback} label={d.feedback} value={arrivals?.total}>
          {arrivals && t.dashboard.accounts(arrivals.accounts)}
        </Figure>
        <Figure href={DASHBOARD_LINKS.themes} label={d.themes} value={summary.data?.themes}>
          {news && d.newThemes(news.new_themes.length)}
        </Figure>
        <Figure href={DASHBOARD_LINKS.requests} label={d.requests} value={requests.data?.length}>
          {runs && d.ranked(runs.ranked)}
        </Figure>
        <Figure href={DASHBOARD_LINKS.stories} label={d.stories} value={stories.data?.length}>
          {runs && d.pushed(runs.stories.pushed)}
        </Figure>
      </ul>
    </section>
  );
}

function Figure({
  href,
  label,
  value,
  children,
}: {
  href: string;
  label: string;
  value: number | undefined;
  children: ReactNode;
}) {
  return (
    <li className="bg-background">
      <Link
        href={href}
        className={cn(
          "flex h-full flex-col gap-0.5 px-4 py-3 transition-colors",
          "outline-none hover:bg-muted/40 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset",
        )}
      >
        <span className="text-xs text-muted-foreground">{label}</span>
        <span className="flex items-baseline gap-2">
          {value === undefined ? (
            <Skeleton className="my-1 h-6 w-12" />
          ) : (
            <Num className="text-2xl leading-tight font-semibold">{value}</Num>
          )}
          <span className="truncate text-xs text-muted-foreground">{children}</span>
        </span>
      </Link>
    </li>
  );
}
