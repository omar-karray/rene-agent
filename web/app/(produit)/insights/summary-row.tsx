"use client";

import type { ReactNode } from "react";
import { ArrowRight } from "lucide-react";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDateTime, type Locale } from "@/lib/i18n/locale";
import { CHANNELS, SEVERITIES, type BugTriage, type InsightsSummary, type Theme, type WatchItem } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiText } from "../_components/ai";
import { useFeedbackSheet } from "../_components/feedback-sheet";
import { SIGNAL_TEXT, SignalBadge } from "../_components/status";
import { Num, SectionLabel } from "../_components/text";

/** The global view on one line: every count is the API's (`GET /insights/summary`), shown as given. */
export function SummaryRow({ summary, locale, t }: { summary: InsightsSummary; locale: Locale; t: Dictionary }) {
  const s = t.summary;
  const asOf = formatDateTime(summary.as_of, locale);
  return (
    <section aria-labelledby="insights-summary" className="flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <SectionLabel id="insights-summary">{s.label}</SectionLabel>
        {asOf && <p className="text-xs text-muted-foreground">{s.asOf(asOf)}</p>}
      </div>
      <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label={s.feedback} value={summary.feedback_total}>
          {s.themed(summary.themed)}
        </Tile>
        <Tile label={s.themes} value={summary.themes}>
          <span className={cn(summary.spikes > 0 && SIGNAL_TEXT.attention)}>{s.spikes(summary.spikes)}</span>
        </Tile>
        <Tile
          label={s.bugs}
          value={summary.bugs}
          extra={
            <span className="flex gap-1">
              {SEVERITIES.map((sev) => (
                <SignalBadge key={sev} signal={sev} title={t.triage.levels[sev]}>
                  {sev} <Num>{summary.bugs_by_severity[sev]}</Num>
                </SignalBadge>
              ))}
            </span>
          }
        >
          <span className={cn(summary.blocking_bugs > 0 && SIGNAL_TEXT.S1)}>{s.blocking(summary.blocking_bugs)}</span>
        </Tile>
        <div className="flex flex-col gap-1.5 rounded-xl border bg-background p-4">
          <dt className="text-xs text-muted-foreground">{s.channels}</dt>
          <dd>
            <ul className="grid grid-cols-2 gap-x-4 gap-y-0.5 text-sm">
              {CHANNELS.map((c) => (
                <li key={c} className="flex justify-between gap-2">
                  <span className="text-muted-foreground">{t.common.channels[c]}</span>
                  <Num>{summary.by_channel[c] ?? 0}</Num>
                </li>
              ))}
            </ul>
          </dd>
        </div>
      </dl>
    </section>
  );
}

function Tile({
  label,
  value,
  extra,
  children,
}: {
  label: string;
  value: number;
  extra?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1 rounded-xl border bg-background p-4">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="flex flex-wrap items-center justify-between gap-2">
        <Num className="text-2xl font-semibold">{value}</Num>
        {extra}
      </dd>
      <dd className="text-xs text-muted-foreground">{children}</dd>
    </div>
  );
}

/**
 * « À regarder »: the rising themes, then the S1 and S2 bugs, in the order the API gave. Each one opens its
 * feedback in the sheet: the theme's members, or the bug's reports when it has no theme.
 */
export function WatchStrip({
  watch,
  themes,
  triage,
  t,
}: {
  watch: WatchItem[];
  themes: Map<number, Theme>;
  triage: Map<number, BugTriage> | undefined;
  t: Dictionary;
}) {
  const sheet = useFeedbackSheet();
  const s = t.summary;
  const open = (item: WatchItem) => {
    const theme = item.theme_id !== null ? themes.get(item.theme_id) : undefined;
    const reports = item.feature_request_id !== null ? triage?.get(item.feature_request_id)?.reports : undefined;
    if (theme) {
      sheet?.open({
        kind: "list",
        title: theme.label,
        description: theme.user_problem,
        filter: { theme: theme.id },
        quotes: theme.quotes,
      });
    } else if (reports) {
      sheet?.open({ kind: "list", title: item.label, filter: { ids: reports } });
    }
  };
  return (
    <section aria-labelledby="insights-watch" className="flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <SectionLabel id="insights-watch">{s.watch}</SectionLabel>
        <p className="text-xs text-muted-foreground">{s.watchHint}</p>
      </div>
      {watch.length === 0 ? (
        <p className="rounded-xl border border-dashed bg-background p-4 text-sm text-muted-foreground">
          {s.watchEmpty}
        </p>
      ) : (
        <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {watch.map((item) => (
            <li key={`${item.kind}:${item.theme_id}:${item.feature_request_id}`}>
              <button
                type="button"
                aria-haspopup="dialog"
                onClick={() => open(item)}
                className={cn(
                  "group flex h-full w-full flex-col gap-1.5 rounded-xl border bg-background p-4 text-left transition-colors",
                  "outline-none hover:border-foreground/30 focus-visible:ring-3 focus-visible:ring-ring/50",
                  item.kind === "spike" ? "border-warn-line" : item.severity === "S1" ? "border-bad-line" : undefined,
                )}
              >
                <span className="flex items-center justify-between gap-2">
                  {item.kind === "spike" ? (
                    <SignalBadge signal="attention">{t.themes.rising}</SignalBadge>
                  ) : (
                    item.severity && (
                      <SignalBadge signal={item.severity} title={t.triage.levels[item.severity]}>
                        {t.triage.badge(item.severity)}
                      </SignalBadge>
                    )
                  )}
                  <ArrowRight
                    className="size-4 text-muted-foreground transition-transform group-hover:translate-x-0.5"
                    aria-hidden
                  />
                </span>
                <span className="font-medium">
                  <AiText lang="fr">{item.label}</AiText>
                </span>
                <span className="text-xs text-muted-foreground">
                  {item.kind === "spike" ? (
                    <>
                      <Num className={cn("font-medium", SIGNAL_TEXT.attention)}>{item.recent}</Num> {s.versus}{" "}
                      <Num>{item.previous}</Num> · {s.lastDays}
                    </>
                  ) : (
                    <>
                      <Num className="font-medium text-foreground">{item.recent}</Num> {s.reports(item.recent)}{" "}
                      {s.lastDays}
                    </>
                  )}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
