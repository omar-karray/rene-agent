"use client";

import type { ReactNode } from "react";
import { ArrowRight } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { risingThemes } from "@/lib/dashboard";
import type { Arrivals } from "@/lib/home";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber } from "@/lib/i18n/locale";
import { CHANNELS } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiText } from "../_components/ai";
import { useThemes } from "../_components/catalog";
import { ErrorNote } from "../_components/error-note";
import { PanelLink, useFeedbackSheet } from "../_components/feedback-sheet";
import { SIGNAL_TEXT } from "../_components/status";
import { Num, SectionLabel } from "../_components/text";
import { ChannelIcon } from "../flux/channel-icon";
import { Sparkline } from "../analyse/sparkline";

const MAX_IDS = 50; // the feedback list's bound (GET /feedback?ids=)

/** The channels' shares, from the darkest: neutral greys that read the same in both themes (numbers are code's). */
const CHANNEL_SHADE = ["bg-foreground/80", "bg-foreground/55", "bg-foreground/35", "bg-foreground/20"] as const;

function Card({ id, title, hint, children }: { id: string; title: string; hint: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="flex flex-col gap-3 rounded-xl border bg-background p-4">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <SectionLabel id={id}>{title}</SectionLabel>
        <p className="text-xs text-muted-foreground">{hint}</p>
      </div>
      {children}
    </section>
  );
}

/**
 * « Ce qui monte »: the five themes that rose most over the last 14 days against the 14 before (the API's trend,
 * ordered by lib/dashboard.ts), each with its 8-week bars; a click opens the theme in the side panel.
 */
export function Rising({ t }: { t: Dictionary }) {
  const d = t.dashboard.rising;
  const themes = useThemes();
  return (
    <Card id="dashboard-rising" title={d.label} hint={d.hint}>
      {themes.isPending ? (
        <Skeleton className="h-40 w-full rounded-lg" />
      ) : themes.isError ? (
        <ErrorNote error={themes.error} />
      ) : (
        <RisingList themes={risingThemes(themes.data)} t={t} />
      )}
    </Card>
  );
}

function RisingList({ themes, t }: { themes: ReturnType<typeof risingThemes>; t: Dictionary }) {
  const d = t.dashboard.rising;
  if (themes.length === 0) return <p className="text-sm text-muted-foreground">{d.empty}</p>;
  return (
    <ul className="-mx-2 flex flex-col">
      {themes.map((theme) => (
        <li key={theme.id}>
          <PanelLink
            to={{ kind: "theme", id: theme.id }}
            aria-label={t.objects.panel.openTheme(theme.label)}
            className={cn(
              "flex w-full items-center gap-3 rounded-md px-2 py-1.5 text-sm transition-colors",
              "outline-none hover:bg-muted/40 focus-visible:bg-muted/60 focus-visible:ring-3 focus-visible:ring-ring/50",
            )}
          >
            <span className="min-w-0 flex-1 truncate font-medium">
              <AiText lang="fr">{theme.label}</AiText>
            </span>
            <Sparkline weeks={theme.trend.weeks} spike={theme.trend.spike} label={t.themes.weeks(theme.trend.weeks)} />
            <span className="w-20 shrink-0 text-right text-xs text-muted-foreground" title={t.dashboard.toDo.risingHint}>
              <Num className={cn("font-medium", theme.trend.spike ? SIGNAL_TEXT.attention : "text-foreground")}>
                {theme.trend.recent}
              </Num>{" "}
              {t.dashboard.toDo.versus} <Num>{theme.trend.previous}</Num>
            </span>
          </PanelLink>
        </li>
      ))}
    </ul>
  );
}

/**
 * « Qui parle »: the window's feedback by channel as one stacked bar (the API's counts; the widths are their shares)
 * and the most active accounts; the button opens the newest of that feedback in the side panel.
 */
export function WhoSpeaks({ arrivals, t }: { arrivals: Arrivals | undefined; t: Dictionary }) {
  const d = t.dashboard.speaking;
  return (
    <Card id="dashboard-speaking" title={d.label} hint={d.hint}>
      {arrivals ? <Speaking arrivals={arrivals} t={t} /> : <Skeleton className="h-40 w-full rounded-lg" />}
    </Card>
  );
}

function Speaking({ arrivals, t }: { arrivals: Arrivals; t: Dictionary }) {
  const locale = useLocale();
  const sheet = useFeedbackSheet();
  const d = t.dashboard.speaking;
  const total = arrivals.total;
  const share = (n: number) => (total > 0 ? (n / total) * 100 : 0);
  const ids = arrivals.feedback_ids.slice(0, MAX_IDS);
  const shares = CHANNELS.map((c) => `${t.common.channels[c]} ${arrivals.by_channel[c]}`).join(", ");
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2">
        <div role="img" aria-label={d.channelsLabel(shares)} className="flex h-2.5 w-full overflow-hidden rounded-full bg-muted">
          {CHANNELS.map((c, i) =>
            arrivals.by_channel[c] > 0 ? (
              <span
                key={c}
                className={cn("h-full border-r border-background last:border-r-0", CHANNEL_SHADE[i])}
                style={{ width: `${share(arrivals.by_channel[c])}%` }}
                title={`${t.common.channels[c]} · ${arrivals.by_channel[c]} (${formatNumber(share(arrivals.by_channel[c]), locale, 0)} %)`}
              />
            ) : null,
          )}
        </div>
        <ul className="grid grid-cols-2 gap-x-6 gap-y-0.5 text-xs">
          {CHANNELS.map((c, i) => (
            <li key={c} className="flex items-center gap-1.5">
              <span aria-hidden className={cn("size-2 shrink-0 rounded-sm", CHANNEL_SHADE[i])} />
              <ChannelIcon channel={c} className="size-3.5 text-muted-foreground" />
              <span className="truncate text-muted-foreground">{t.common.channels[c]}</span>
              <Num className="ml-auto">{arrivals.by_channel[c]}</Num>
            </li>
          ))}
        </ul>
      </div>
      {arrivals.top_accounts.length > 0 && (
        <div className="flex flex-col gap-1 text-sm">
          <span className="text-xs text-muted-foreground">{d.accounts}</span>
          <ul className="flex flex-col gap-0.5">
            {arrivals.top_accounts.map((account) => (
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
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
        <span>
          {arrivals.unattributed > 0 && d.unattributed(arrivals.unattributed)}
          {arrivals.flagged > 0 && <span className={cn("ml-2", SIGNAL_TEXT.attention)}>{d.flagged(arrivals.flagged)}</span>}
        </span>
        {ids.length > 0 && (
          <Button
            variant="ghost"
            size="sm"
            className="h-auto px-0 text-xs hover:bg-transparent hover:underline"
            aria-haspopup="dialog"
            onClick={() => sheet?.open({ kind: "list", title: d.feedbackTitle, filter: { ids } })}
          >
            {arrivals.feedback_ids.length > MAX_IDS ? d.seeLatest(MAX_IDS) : d.seeFeedback(ids.length)}
            <ArrowRight aria-hidden />
          </Button>
        )}
      </div>
    </div>
  );
}
