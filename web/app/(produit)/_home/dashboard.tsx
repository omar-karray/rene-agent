"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ExternalLink, Mail } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { useChatModel } from "@/lib/chat-model";
import { BRAND } from "@/lib/brand";
import { chatModel, modelFamily } from "@/lib/health";
import { DASHBOARD_LINKS } from "@/lib/dashboard";
import { homeApi, type LastRuns } from "@/lib/home";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDate, formatTime, type Locale } from "@/lib/i18n/locale";
import { useStories } from "@/lib/objects";
import { cn } from "@/lib/utils";
import { useRequests } from "../_components/catalog";
import { ErrorNote } from "../_components/error-note";
import { SIGNAL_TEXT } from "../_components/status";
import { Num, PageHeader } from "../_components/text";
import { ToDoList } from "./to-do-list";
import { Rising, WhoSpeaks } from "./trends";

/**
 * The Tableau de bord (/, TU.7): « what needs me today? ». In reading order: the window since the last visit and the
 * digest button; five small tiles, one number and one line each, every one a link to its page; « À traiter », one
 * line per item in an order code fixes (lib/dashboard.ts), each opening its side panel; « Ce qui monte » and « Qui
 * parle »; René's status on one quiet line. Every number is the API's (`GET /home/since`, `/insights/summary`,
 * `/requests`, `/stories`, `/themes`), shown as given: no model is called to draw this page.
 */
export function Dashboard() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const news = useQuery({ queryKey: ["home-since"], queryFn: homeApi.since });
  const since = formatDate(news.data?.since ?? null, locale);
  const until = formatDate(news.data?.until ?? null, locale);
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-start justify-between gap-x-8 gap-y-4">
        <div className="flex flex-col gap-1">
          <p className="text-xs font-medium text-muted-foreground">{t.dashboard.tagline}</p>
          <PageHeader title={t.screens.accueil.title} subtitle={t.screens.accueil.subtitle} />
        </div>
        <div className="flex flex-col items-end gap-2">
          <div className="flex flex-wrap items-center justify-end gap-x-3 gap-y-2">
            <p className="text-sm text-muted-foreground" title={t.dashboard.windowHint}>
              {t.dashboard.window}
              {since && until && (
                <>
                  {" · "}
                  <span className="font-medium text-foreground">{t.dashboard.windowDates(since, until)}</span>
                </>
              )}
            </p>
            <DigestButton t={t} />
          </div>
        </div>
      </div>

      {news.isError ? (
        <ErrorNote error={news.error} />
      ) : (
        <>
          <Tiles arrivals={news.data?.arrivals} runs={news.data?.last_runs} t={t} />
          <ToDoList news={news.data} t={t} />
          <div className="grid gap-4 lg:grid-cols-2">
            <Rising t={t} />
            <WhoSpeaks arrivals={news.data?.arrivals} t={t} />
          </div>
          <ReneLine runs={news.data?.last_runs} locale={locale} t={t} />
        </>
      )}
    </div>
  );
}

function DigestButton({ t }: { t: Dictionary }) {
  const send = useMutation({ mutationFn: homeApi.sendDigest });
  return (
    <div className="flex max-w-md flex-col items-end gap-2">
      <Button variant="outline" size="sm" onClick={() => send.mutate()} disabled={send.isPending} title={t.digest.hint}>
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

// ── The tiles ───────────────────────────────────────────────────────────────────────────────────────

function Tiles({
  arrivals,
  runs,
  t,
}: {
  arrivals: { total: number; accounts: number } | undefined;
  runs: LastRuns | undefined;
  t: Dictionary;
}) {
  const d = t.dashboard.tiles;
  const summary = useQuery({ queryKey: ["insights-summary"], queryFn: api.insightsSummary });
  const requests = useRequests();
  const stories = useStories();
  const waiting = stories.data?.filter((s) => s.waiting).length;
  const s = summary.data;
  return (
    <section aria-label={d.label}>
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        <Tile href={DASHBOARD_LINKS.feedback} label={d.feedback} value={arrivals?.total}>
          {arrivals && t.dashboard.accounts(arrivals.accounts)}
        </Tile>
        <Tile href={DASHBOARD_LINKS.themes} label={d.themes} value={s?.themes}>
          {s && <span className={cn(s.spikes > 0 && SIGNAL_TEXT.attention)}>{d.rising(s.spikes)}</span>}
        </Tile>
        <Tile href={DASHBOARD_LINKS.bugs} label={d.bugs} value={s?.bugs}>
          {s && <span className={cn(s.blocking_bugs > 0 && SIGNAL_TEXT.S1)}>{d.blocking(s.blocking_bugs)}</span>}
        </Tile>
        <Tile href={DASHBOARD_LINKS.requests} label={d.requests} value={requests.data?.length}>
          {runs && d.ranked(runs.ranked)}
        </Tile>
        <Tile href={DASHBOARD_LINKS.stories} label={d.stories} value={stories.data?.length}>
          {waiting !== undefined && d.toReview(waiting)}
        </Tile>
      </ul>
    </section>
  );
}

function Tile({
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
    <li>
      <Link
        href={href}
        className={cn(
          "flex h-full flex-col gap-0.5 rounded-xl border bg-background px-4 py-3 transition-colors",
          "outline-none hover:border-foreground/30 focus-visible:ring-3 focus-visible:ring-ring/50",
        )}
      >
        <span className="text-xs text-muted-foreground">{label}</span>
        {value === undefined ? (
          <Skeleton className="my-1 h-6 w-12" />
        ) : (
          <Num className="text-2xl leading-tight font-semibold">{value}</Num>
        )}
        <span className="min-h-4 text-xs text-muted-foreground">{children}</span>
      </Link>
    </li>
  );
}

// ── René's status ───────────────────────────────────────────────────────────────────────────────────

/**
 * One quiet line: the last runs (stamped by the real clock, never windowed) and the model that answers now (the
 * header chip's, same query).
 */
function ReneLine({ runs, locale, t }: { runs: LastRuns | undefined; locale: Locale; t: Dictionary }) {
  const d = t.dashboard.rene;
  const llm = useQuery({ queryKey: ["health", "llm"], queryFn: api.llmHealth, refetchInterval: 30_000 });
  const choice = useChatModel();
  const answering = llm.data ? chatModel(llm.data, choice) : null;
  const model = answering ? modelFamily(answering) : null;
  // The date and the minute: a run's seconds tell the PO nothing.
  const at = (iso: string) => [formatDate(iso, locale), formatTime(iso, locale)].filter(Boolean).join(" · ");
  if (!runs) return <Skeleton className="h-4 w-2/3" />;
  return (
    <p className="flex flex-wrap items-center gap-x-2 gap-y-1 border-t pt-4 text-xs text-muted-foreground">
      <span className="font-medium text-foreground">{BRAND.name}</span>
      <span aria-hidden>·</span>
      {runs.analysis ? (
        <Link href={DASHBOARD_LINKS.themes} className="underline-offset-2 hover:text-foreground hover:underline">
          {d.analysis(runs.analysis.run_id, at(runs.analysis.finished_at))}
        </Link>
      ) : (
        <span>{d.noAnalysis}</span>
      )}
      <span aria-hidden>·</span>
      {runs.prioritize ? (
        <Link href={DASHBOARD_LINKS.ranking} className="underline-offset-2 hover:text-foreground hover:underline">
          {d.prioritize(runs.prioritize.run_id, at(runs.prioritize.finished_at))}
        </Link>
      ) : (
        <span>{d.noPrioritize}</span>
      )}
      {model && (
        <>
          <span aria-hidden>·</span>
          <span title={answering ?? undefined}>{d.model(model)}</span>
        </>
      )}
    </p>
  );
}
