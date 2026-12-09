"use client";

import { useQuery } from "@tanstack/react-query";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { byReach } from "@/lib/requests";
import { useRequests } from "../_components/catalog";
import { ErrorNote } from "../_components/error-note";
import { RequestCards, useRequestView, ViewSwitch } from "../demandes/request-cards";
import { RequestTable, useJoins } from "../demandes/request-table";

/*
 * « Hors thème »: the requests born from feedback no theme groups (« signal isolé »), stated once at the top rather
 * than on every row. Code counts everything here (the API's summary, the catalogue); René wrote each request's title
 * and description (violet). Two views of the same requests, by reach, shared with Demandes (request-cards.tsx):
 * cards or the table. The PO's choice is kept per browser.
 */

export function OutsideThemes({ t }: { t: Dictionary }) {
  const o = t.analyse.outside;
  const summary = useQuery({ queryKey: ["insights-summary"], queryFn: api.insightsSummary });
  const requests = useRequests();
  const joins = useJoins();
  const [view, setView] = useRequestView("po-copilot.analyse.outside-view.v1");
  const isolated = requests.data?.filter((r) => r.theme_id === null).sort(byReach);

  return (
    <div className="flex flex-col gap-5">
      <section aria-labelledby="outside-summary" className="flex flex-wrap items-end justify-between gap-x-8 gap-y-3">
        <div className="flex max-w-3xl min-w-0 flex-col gap-1">
          <h2 id="outside-summary" className="font-semibold">
            {isolated ? o.headline(isolated.length) : o.headline(0)}
          </h2>
          {summary.isPending ? (
            <Skeleton className="h-5 w-96 max-w-full" />
          ) : summary.isError ? (
            <ErrorNote error={summary.error} />
          ) : (
            <p className="text-sm text-muted-foreground">
              {o.why(summary.data.feedback_total - summary.data.themed, summary.data.feedback_total)}
            </p>
          )}
        </div>
        {isolated && isolated.length > 0 && <ViewSwitch view={view} onView={setView} t={t} />}
      </section>

      {requests.isPending ? (
        <Skeleton className="h-64 w-full rounded-xl" />
      ) : requests.isError ? (
        <ErrorNote error={requests.error} />
      ) : !isolated || isolated.length === 0 ? (
        <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">
          {o.requestsEmpty}
        </p>
      ) : view === "list" ? (
        <RequestTable requests={isolated} joins={joins} t={t} isolatedTag={false} />
      ) : (
        <RequestCards requests={isolated} joins={joins} t={t} showTheme={false} label="outside-summary" />
      )}
    </div>
  );
}
