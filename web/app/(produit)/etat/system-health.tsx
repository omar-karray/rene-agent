"use client";

import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { CHECK_TONE, OVERALL_TONE, checkLabel, type HealthReport } from "@/lib/health";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDateTime, type Locale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { StatusDot, StatusPill } from "../_components/status";
import { SectionLabel } from "../_components/text";

const REFRESH_MS = 15_000;

/**
 * « État du système », the last section of Réglages: the overall state in one line, when it was last checked (and a
 * check now), then each service and its state. For a PO: no latencies, no versions; a service's detail shows only
 * when it does not answer normally.
 */
export function SystemStatus({ locale, t }: { locale: Locale; t: Dictionary }) {
  return (
    <section id="etat" aria-labelledby="settings-system" className="flex scroll-mt-20 flex-col gap-3">
      <div className="flex flex-col gap-0.5">
        <SectionLabel id="settings-system">{t.screens.etat.title}</SectionLabel>
        <p className="text-sm text-muted-foreground">{t.screens.etat.subtitle(REFRESH_MS / 1000)}</p>
      </div>
      <HealthBody locale={locale} t={t} />
    </section>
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
      <Checks report={report} t={t} />
    </div>
  );
}

type OverviewProps = { report: HealthReport; checkedAt: string | null; refresh: ReactNode; t: Dictionary };

function Overview({ report, checkedAt, refresh, t }: OverviewProps) {
  const overall = t.health.overall[report.status];
  return (
    <div className="flex flex-col gap-3 rounded-xl border bg-background p-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex flex-col gap-0.5">
        <p className="flex items-center gap-2 font-medium">
          <StatusDot tone={OVERALL_TONE[report.status]} />
          {overall.label}
        </p>
        <p className="text-sm text-muted-foreground">{overall.description}</p>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        {checkedAt && (
          <p className="text-xs text-muted-foreground">
            {t.health.lastCheck} <span className="text-foreground">{checkedAt}</span>
          </p>
        )}
        {refresh}
      </div>
    </div>
  );
}

function Checks({ report, t }: { report: HealthReport; t: Dictionary }) {
  if (report.checks === null) {
    return (
      <p className="rounded-xl border border-dashed bg-background p-4 text-sm text-muted-foreground">
        {t.health.noDetails}
      </p>
    );
  }
  return (
    <ul className="flex flex-col divide-y rounded-xl border bg-background">
      {/* The console's demo switch is not a service the PO depends on: its row stays in the console. */}
      {report.checks
        .filter((check) => check.id !== "llm_replay")
        .map((check) => (
          <li
            key={check.id}
            className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2.5 text-sm"
          >
            <span className="flex min-w-0 flex-col">
              <span>{checkLabel(check, t)}</span>
              {/* The server's detail is French free text, shown only when the service is not fine. */}
              {check.status !== "ok" && check.status !== "disabled" && check.detail && (
                <span lang="fr" className="text-xs text-muted-foreground">
                  {check.detail}
                </span>
              )}
            </span>
            <StatusPill tone={CHECK_TONE[check.status]} label={t.health.status[check.status]} />
          </li>
        ))}
    </ul>
  );
}
