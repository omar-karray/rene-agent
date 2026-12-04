"use client";

import type { ReactNode } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRight, ExternalLink, Mail } from "lucide-react";
import Link from "next/link";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { homeApi, STORY_STATUSES, type BugNews, type LastRuns, type News } from "@/lib/home";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDate, formatDateTime, type Locale } from "@/lib/i18n/locale";
import { CHANNELS } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiText } from "../_components/ai";
import { ErrorNote } from "../_components/error-note";
import { useFeedbackSheet } from "../_components/feedback-sheet";
import { SIGNAL_TEXT, SignalBadge } from "../_components/status";
import { Num, SectionLabel } from "../_components/text";

const MAX_IDS = 50; // the feedback list's bound (GET /feedback?ids=)

/**
 * Home's « Depuis votre dernière visite » (TT.7): what changed in the week before the demo clock, as the API counted
 * it (`GET /home/since`), and the button that sends the same news as the weekly digest (T8.3). No ranking moves and
 * no time-saved figure (owner, 2026-12-04). The last runs are totals, never windowed: their rows carry the real clock.
 */
export function SinceLastVisit() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const news = useQuery({ queryKey: ["home-since"], queryFn: homeApi.since });
  const since = formatDate(news.data?.since ?? null, locale);
  const until = formatDate(news.data?.until ?? null, locale);
  return (
    <section aria-labelledby="since-last-visit" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-1">
          <SectionLabel id="since-last-visit">{t.news.label}</SectionLabel>
          <p className="text-sm text-muted-foreground">
            {since && until && <span className="font-medium text-foreground">{t.news.window(since, until)}</span>}
            {since && until && " · "}
            {t.news.hint}
          </p>
        </div>
        <DigestButton t={t} />
      </div>
      {news.isPending ? (
        <Skeleton className="h-64 w-full rounded-xl" />
      ) : news.isError ? (
        <ErrorNote error={news.error} />
      ) : (
        <NewsBody news={news.data} locale={locale} t={t} />
      )}
    </section>
  );
}

function DigestButton({ t }: { t: Dictionary }) {
  const send = useMutation({ mutationFn: homeApi.sendDigest });
  return (
    <div className="flex max-w-md flex-col items-end gap-2">
      <Button variant="outline" onClick={() => send.mutate()} disabled={send.isPending} title={t.digest.hint}>
        <Mail aria-hidden />
        {t.digest.send}
      </Button>
      {send.isSuccess && (
        <p role="status" className="text-right text-sm text-muted-foreground">
          {t.digest.sent(send.data.to)}{" "}
          <a
            href={send.data.mailbox_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 text-foreground underline-offset-2 hover:underline"
          >
            {t.digest.open}
            <ExternalLink className="size-3" aria-hidden />
          </a>
        </p>
      )}
      {send.isError && <ErrorNote error={send.error} byStatus={{ 502: t.digest.failed }} />}
    </div>
  );
}

function NewsBody({ news, locale, t }: { news: News; locale: Locale; t: Dictionary }) {
  return (
    <div className="flex flex-col gap-3">
      <div className="grid gap-3 lg:grid-cols-3">
        <ArrivalsCard news={news} t={t} />
        <ThemesCard news={news} locale={locale} t={t} />
        <BugsCard bugs={news.bugs} locale={locale} t={t} />
      </div>
      <AgentRow runs={news.last_runs} locale={locale} t={t} />
    </div>
  );
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-3 rounded-xl border bg-background p-4">
      <SectionLabel>{title}</SectionLabel>
      {children}
    </div>
  );
}

function ArrivalsCard({ news, t }: { news: News; t: Dictionary }) {
  const sheet = useFeedbackSheet();
  const a = news.arrivals;
  const n = t.news;
  const ids = a.feedback_ids.slice(0, MAX_IDS);
  return (
    <Card title={n.feedback}>
      <div className="flex flex-wrap items-baseline gap-x-2">
        <Num className="text-3xl font-semibold">{a.total}</Num>
        <span className="text-sm text-muted-foreground">
          {n.accounts(a.accounts)}
          {a.unattributed > 0 && ` · ${n.unattributed(a.unattributed)}`}
        </span>
      </div>
      <ul className="grid grid-cols-2 gap-x-4 gap-y-0.5 text-sm">
        {CHANNELS.map((c) => (
          <li key={c} className="flex justify-between gap-2">
            <span className="text-muted-foreground">{t.common.channels[c]}</span>
            <Num>{a.by_channel[c]}</Num>
          </li>
        ))}
      </ul>
      {a.top_accounts.length > 0 && (
        <div className="flex flex-col gap-1 text-sm">
          <span className="text-xs text-muted-foreground">{n.topAccounts}</span>
          <ul className="flex flex-col gap-0.5">
            {a.top_accounts.map((account) => (
              <li key={account.account_id} className="flex justify-between gap-2">
                <span className="truncate">
                  {account.name}
                  {account.segment && (
                    <span className="text-muted-foreground"> · {t.common.segments[account.segment]}</span>
                  )}
                </span>
                <Num>{account.feedback}</Num>
              </li>
            ))}
          </ul>
        </div>
      )}
      {a.flagged > 0 && <p className={cn("text-sm", SIGNAL_TEXT.attention)}>{n.flagged(a.flagged)}</p>}
      {ids.length > 0 && (
        <Button
          variant="ghost"
          size="sm"
          className="w-fit px-0 hover:bg-transparent hover:underline"
          aria-haspopup="dialog"
          onClick={() => sheet?.open({ kind: "list", title: n.feedbackTitle, filter: { ids } })}
        >
          {a.feedback_ids.length > MAX_IDS ? n.seeLatest(MAX_IDS) : n.seeFeedback(ids.length)}
          <ArrowRight aria-hidden />
        </Button>
      )}
    </Card>
  );
}

/** A theme (or a bug of a theme) that opens its members in the side sheet. */
function ThemeButton({ themeId, label, children }: { themeId: number | null; label: string; children: ReactNode }) {
  const sheet = useFeedbackSheet();
  if (themeId === null || !sheet) return <div className="flex flex-col gap-0.5">{children}</div>;
  return (
    <button
      type="button"
      aria-haspopup="dialog"
      onClick={() => sheet.open({ kind: "list", title: label, filter: { theme: themeId } })}
      className="flex w-full flex-col gap-0.5 rounded-md text-left outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      {children}
    </button>
  );
}

function ThemesCard({ news, locale, t }: { news: News; locale: Locale; t: Dictionary }) {
  const n = t.news;
  return (
    <Card title={n.newThemes}>
      {news.new_themes.length === 0 ? (
        <p className="text-sm text-muted-foreground">{n.newThemesEmpty}</p>
      ) : (
        <ul className="flex flex-col gap-2 text-sm">
          {news.new_themes.map((theme) => (
            <li key={theme.theme_id}>
              <ThemeButton themeId={theme.theme_id} label={theme.label}>
                <span className="font-medium">
                  <AiText lang="fr">{theme.label}</AiText>
                </span>
                <span className="text-xs text-muted-foreground">
                  {n.themeFacts(theme.size, formatDate(theme.first_feedback_at, locale) ?? "—")}
                </span>
              </ThemeButton>
            </li>
          ))}
        </ul>
      )}
      <SectionLabel className="mt-1">{n.spikes}</SectionLabel>
      {news.spikes.length === 0 ? (
        <p className="text-sm text-muted-foreground">{n.spikesEmpty}</p>
      ) : (
        <ul className="flex flex-col gap-2 text-sm">
          {news.spikes.map((spike) => (
            <li key={spike.theme_id}>
              <ThemeButton themeId={spike.theme_id} label={spike.label}>
                <span className="flex flex-wrap items-center gap-2">
                  <SignalBadge signal="attention">{t.themes.rising}</SignalBadge>
                  <span className="font-medium">
                    <AiText lang="fr">{spike.label}</AiText>
                  </span>
                </span>
                <span className={cn("text-xs", SIGNAL_TEXT.attention)}>
                  {n.spikeFacts(spike.recent, spike.previous)}
                </span>
              </ThemeButton>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function BugsCard({ bugs, locale, t }: { bugs: BugNews[]; locale: Locale; t: Dictionary }) {
  const n = t.news;
  return (
    <Card title={n.bugs}>
      {bugs.length === 0 ? (
        <p className="text-sm text-muted-foreground">{n.bugsEmpty}</p>
      ) : (
        <ul className="flex flex-col gap-2 text-sm">
          {bugs.map((bug) => {
            const first = formatDate(bug.first_report, locale);
            return (
              <li key={bug.feature_request_id}>
                <ThemeButton themeId={bug.theme_id} label={bug.title}>
                  <span className="flex flex-wrap items-center gap-2">
                    <SignalBadge signal={bug.severity} title={t.triage.levels[bug.severity]}>
                      {t.triage.badge(bug.severity)}
                    </SignalBadge>
                    {bug.new && <SignalBadge signal="neutral">{n.newBug}</SignalBadge>}
                    <span className="font-medium">
                      <AiText lang="fr">{bug.title}</AiText>
                    </span>
                  </span>
                  <span className="text-xs text-muted-foreground">
                    {t.triage.accounts(bug.accounts, 0)}
                    {first && ` · ${n.firstReport(first)}`} · {n.newReports(bug.new_reports)}
                  </span>
                </ThemeButton>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

/** The last runs' totals, as they left them (real clock): never filtered by the window above. */
function AgentRow({ runs, locale, t }: { runs: LastRuns; locale: Locale; t: Dictionary }) {
  const n = t.news;
  const finished = (iso: string) => {
    const at = formatDateTime(iso, locale);
    return at ? ` · ${n.finishedAt(at)}` : "";
  };
  return (
    <div className="flex flex-col gap-2 rounded-xl border border-dashed bg-background/60 p-4">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <SectionLabel>{n.agent}</SectionLabel>
        <p className="text-xs text-muted-foreground">{n.agentHint}</p>
      </div>
      <dl className="grid gap-3 text-sm sm:grid-cols-3">
        <AgentFact href="/insights" title={runs.analysis ? n.analysis(runs.analysis.run_id) : n.noAnalysis}>
          {runs.analysis && `${n.analysisFacts(runs.themes, runs.requests, runs.bugs)}${finished(runs.analysis.finished_at)}`}
        </AgentFact>
        <AgentFact href="/priorisation" title={runs.prioritize ? n.prioritize(runs.prioritize.run_id) : n.noPrioritize}>
          {runs.prioritize && `${n.ranked(runs.ranked)}${finished(runs.prioritize.finished_at)}`}
        </AgentFact>
        <AgentFact href="/stories" title={n.stories}>
          {STORY_STATUSES.map((status) => n.storyStatuses[status](runs.stories[status])).join(" · ")}
        </AgentFact>
      </dl>
    </div>
  );
}

function AgentFact({ href, title, children }: { href: string; title: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt>
        <Link href={href} className="font-medium underline-offset-2 hover:underline">
          {title}
        </Link>
      </dt>
      <dd className="text-muted-foreground">{children}</dd>
    </div>
  );
}
