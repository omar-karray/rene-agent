"use client";

import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { CHECK_TONE, OVERALL_TONE, checkLabel, shortModel, type HealthReport } from "@/lib/health";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDateTime, formatLatency, type Locale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { StatusDot, StatusPill } from "../_components/status";

const REFRESH_MS = 15_000;

/** The system status page, for the PO: overall state, one row per check, last check time, background refresh. */
export function SystemHealth() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold tracking-tight">{t.screens.etat.title}</h1>
        <p className="text-muted-foreground">{t.screens.etat.subtitle(REFRESH_MS / 1000)}</p>
      </div>
      <HealthBody locale={locale} t={t} />
    </div>
  );
}

function HealthBody({ locale, t }: { locale: Locale; t: Dictionary }) {
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: REFRESH_MS });

  if (health.isPending) return <Skeleton className="h-64 w-full rounded-xl" />;

  const refresh = (
    <Button variant="outline" size="sm" onClick={() => health.refetch()} disabled={health.isFetching}>
      <RefreshCw className={cn(health.isFetching && "animate-spin")} />
      {t.health.refresh}
    </Button>
  );

  const report = health.data;
  // Never got an answer: the API itself is out of reach (a 503 with a report is an answer, see lib/api.ts).
  if (!report) {
    return (
      <div className="flex flex-col gap-3 rounded-xl border border-bad-line bg-bad-subtle p-5 text-bad">
        <p className="flex items-center gap-2 font-medium">
          <StatusDot tone="bad" />
          {t.health.unreachable}
        </p>
        <p className="text-sm">{t.health.unreachableHint}</p>
        {health.error && (
          <p className="text-xs text-bad">
            {t.health.technicalDetail} {health.error.message}
          </p>
        )}
        <div>{refresh}</div>
      </div>
    );
  }

  // The API's own clock when it sends one; otherwise the moment this page received the answer.
  const checkedAt = formatDateTime(report.checkedAt ?? new Date(health.dataUpdatedAt).toISOString(), locale);

  return (
    <div className="flex flex-col gap-4">
      {health.isError && (
        <p className="rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
          {t.health.stale}
        </p>
      )}
      <Overview report={report} checkedAt={checkedAt} refresh={refresh} t={t} />
      <Checks report={report} locale={locale} t={t} />
    </div>
  );
}

type OverviewProps = { report: HealthReport; checkedAt: string | null; refresh: ReactNode; t: Dictionary };

function Overview({ report, checkedAt, refresh, t }: OverviewProps) {
  const overall = t.health.overall[report.status];
  return (
    <section className="flex flex-col gap-4 rounded-xl border bg-background p-5 md:flex-row md:items-start md:justify-between">
      <div className="flex flex-col gap-1">
        <p className="flex items-center gap-2 text-lg font-semibold">
          <StatusDot tone={OVERALL_TONE[report.status]} className="size-3" />
          {overall.label}
        </p>
        <p className="text-sm text-muted-foreground">{overall.description}</p>
        <dl className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-sm">
          {report.llm && (
            <div className="flex gap-1.5">
              <dt className="text-muted-foreground">{t.health.activeModel}</dt>
              <dd className="font-medium">
                {t.badge.providers[report.llm.active]}
                {report.llm.model && ` · ${shortModel(report.llm.model)}`}
              </dd>
            </div>
          )}
          {report.version && (
            <div className="flex gap-1.5">
              <dt className="text-muted-foreground">{t.health.version}</dt>
              <dd className="font-medium">{report.version}</dd>
            </div>
          )}
        </dl>
      </div>
      <div className="flex flex-col items-start gap-2 md:items-end">
        {checkedAt && (
          <p className="text-sm text-muted-foreground">
            {t.health.lastCheck} <span className="font-medium text-foreground">{checkedAt}</span>
          </p>
        )}
        {refresh}
      </div>
    </section>
  );
}

function Checks({ report, locale, t }: { report: HealthReport; locale: Locale; t: Dictionary }) {
  if (report.checks === null) {
    return (
      <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">
        {t.health.noDetails}
      </p>
    );
  }
  const columns = t.health.columns;
  return (
    <section className="overflow-x-auto rounded-xl border bg-background">
      <table className="w-full text-sm">
        <thead className="border-b bg-muted/50 text-left text-xs text-muted-foreground">
          <tr>
            <th className="px-4 py-2 font-medium">{columns.service}</th>
            <th className="px-4 py-2 font-medium">{columns.status}</th>
            <th className="px-4 py-2 text-right font-medium">{columns.latency}</th>
            <th className="px-4 py-2 font-medium">{columns.detail}</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {report.checks.map((check) => (
            <tr key={check.id} className="align-top">
              <td className="px-4 py-3">
                <p className="font-medium">{checkLabel(check, t)}</p>
                <p className="text-xs text-muted-foreground">{check.required ? t.health.required : t.health.optional}</p>
              </td>
              <td className="px-4 py-3">
                <StatusPill tone={CHECK_TONE[check.status]} label={t.health.status[check.status]} />
              </td>
              <td className="px-4 py-3 text-right whitespace-nowrap tabular-nums">
                {formatLatency(check.latency_ms, locale)}
              </td>
              {/* The server's detail is French free text, shown as-is in both locales. */}
              <td className="px-4 py-3 text-muted-foreground" lang="fr">
                {check.detail ?? "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
