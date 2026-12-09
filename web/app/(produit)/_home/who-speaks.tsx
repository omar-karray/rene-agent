"use client";

import { ArrowRight } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { DASHBOARD_LINKS } from "@/lib/dashboard";
import type { Arrivals } from "@/lib/home";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber } from "@/lib/i18n/locale";
import { CHANNELS } from "@/lib/product";
import { cn } from "@/lib/utils";
import { useFeedbackSheet } from "../_components/feedback-sheet";
import { SIGNAL_TEXT } from "../_components/status";
import { Num } from "../_components/text";
import { ChannelIcon } from "../flux/channel-icon";
import { Block } from "./blocks";

const MAX_IDS = 50; // the feedback list's bound (GET /feedback?ids=)

/** The channels' shares, from the darkest: neutral greys that read the same in both themes (numbers are code's). */
const CHANNEL_SHADE = ["bg-foreground/80", "bg-foreground/55", "bg-foreground/35", "bg-foreground/20"] as const;

/**
 * « Qui parle »: the window's feedback by channel as one stacked bar (the API's counts; the widths are their shares)
 * beside the most active accounts; the button opens the newest of that feedback in the side panel.
 */
export function WhoSpeaks({ arrivals, t }: { arrivals: Arrivals | undefined; t: Dictionary }) {
  const d = t.dashboard.speaking;
  return (
    <Block id="dashboard-speaking" title={d.label} hint={d.hint} href={DASHBOARD_LINKS.feedback} t={t}>
      <div className="p-4">
        {arrivals ? <Speaking arrivals={arrivals} t={t} /> : <Skeleton className="h-32 w-full rounded-lg" />}
      </div>
    </Block>
  );
}

function Speaking({ arrivals, t }: { arrivals: Arrivals; t: Dictionary }) {
  const locale = useLocale();
  const sheet = useFeedbackSheet();
  const d = t.dashboard.speaking;
  const total = arrivals.total;
  const share = (n: number) => (total > 0 ? (n / total) * 100 : 0);
  const percent = (n: number) => formatNumber(share(n), locale, 0);
  const ids = arrivals.feedback_ids.slice(0, MAX_IDS);
  const shares = CHANNELS.map((c) => `${t.common.channels[c]} ${arrivals.by_channel[c]}`).join(", ");
  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-x-10 gap-y-5 md:grid-cols-2">
        <div className="flex flex-col gap-2">
          <span className="text-xs text-muted-foreground">{d.channels}</span>
          <div
            role="img"
            aria-label={d.channelsLabel(shares)}
            className="flex h-2.5 w-full overflow-hidden rounded-full bg-muted"
          >
            {CHANNELS.map((c, i) =>
              arrivals.by_channel[c] > 0 ? (
                <span
                  key={c}
                  className={cn("h-full border-r border-background last:border-r-0", CHANNEL_SHADE[i])}
                  style={{ width: `${share(arrivals.by_channel[c])}%` }}
                  title={`${t.common.channels[c]} · ${arrivals.by_channel[c]} (${percent(arrivals.by_channel[c])} %)`}
                />
              ) : null,
            )}
          </div>
          <ul className="flex flex-col gap-0.5 text-sm">
            {CHANNELS.map((c, i) => (
              <li key={c} className="flex items-center gap-1.5">
                <span aria-hidden className={cn("size-2 shrink-0 rounded-sm", CHANNEL_SHADE[i])} />
                <ChannelIcon channel={c} className="size-3.5 text-muted-foreground" />
                <span className="truncate">{t.common.channels[c]}</span>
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
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t pt-3 text-xs text-muted-foreground">
        <span>
          {arrivals.unattributed > 0 && d.unattributed(arrivals.unattributed)}
          {arrivals.flagged > 0 && (
            <span className={cn("ml-2", SIGNAL_TEXT.attention)}>{d.flagged(arrivals.flagged)}</span>
          )}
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
