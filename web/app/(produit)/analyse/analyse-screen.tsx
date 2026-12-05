"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useLocale } from "@/components/locale";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { byReach } from "@/lib/requests";
import { useRequests, useThemes } from "../_components/catalog";
import { ErrorNote } from "../_components/error-note";
import { Num, PageHeader, SectionLabel } from "../_components/text";
import { OnUrlParam, replaceUrlParam } from "../_components/url-param";
import { RequestTable, useJoins } from "../demandes/request-table";
import { InjectSignal, ThemesRunPanel, useThemesRuns } from "./inject-signal";
import { ThemesBody } from "./theme-list";

/** The page's two views, in `?tab=`: the themes by default (no parameter), what formed no theme apart. */
type View = "themes" | "hors-theme";
const viewOf = (value: string | null): View => (value === "hors-theme" ? "hors-theme" : "themes");

/**
 * Analyse (/analyse, TU.7: « what did René understand? »; the Thèmes page before). Two tabs, the choice in the
 * address: « Thèmes » (theme-list.tsx: one card per theme) and « Hors thème » (the feedback no theme holds, counted
 * by the API, and the requests born outside any theme). The injected-signal demo and its run sit in the header, as
 * they did on Thèmes. Both tabs stay mounted, so a run followed on one survives a look at the other.
 */
export function AnalyseScreen() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const runs = useThemesRuns();
  const [view, setView] = useState<View>("themes");
  const themes = useThemes();
  const requests = useRequests();
  const outside = requests.data?.filter((f) => f.theme_id === null).length;

  const show = (next: View) => {
    setView(next);
    replaceUrlParam("tab", next === "themes" ? null : next);
  };

  return (
    <div className="flex flex-col gap-6">
      <OnUrlParam name="tab" onValue={(value) => setView(viewOf(value))} />
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PageHeader title={t.screens.analyse.title} subtitle={t.screens.analyse.subtitle} />
        <InjectSignal runs={runs} t={t} />
      </div>
      <ThemesRunPanel runs={runs} locale={locale} t={t} />
      <Tabs value={view} onValueChange={(value) => show(viewOf(value))} className="gap-6">
        <TabsList variant="line" aria-label={t.analyse.tabs.label}>
          <TabsTrigger value="themes">
            {t.analyse.tabs.themes}
            {themes.data && <Num className="text-xs text-muted-foreground">{themes.data.length}</Num>}
          </TabsTrigger>
          <TabsTrigger value="hors-theme">
            {t.analyse.tabs.outside}
            {outside !== undefined && <Num className="text-xs text-muted-foreground">{outside}</Num>}
          </TabsTrigger>
        </TabsList>
        <TabsContent value="themes" forceMount className="data-[state=inactive]:hidden">
          <ThemesBody t={t} fresh={runs.fresh} onOutside={() => show("hors-theme")} />
        </TabsContent>
        <TabsContent value="hors-theme" forceMount className="flex flex-col gap-8 data-[state=inactive]:hidden">
          <OutsideThemes t={t} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

/**
 * « Hors thème »: what the grouping left alone, stated plainly. The feedback in no theme (the API's two counts,
 * `GET /insights/summary`), then the requests no theme carries (« signal isolé »), as the Demandes catalogue lists
 * them.
 */
function OutsideThemes({ t }: { t: Dictionary }) {
  const o = t.analyse.outside;
  const summary = useQuery({ queryKey: ["insights-summary"], queryFn: api.insightsSummary });
  const requests = useRequests();
  const joins = useJoins();
  const isolated = requests.data?.filter((f) => f.theme_id === null).sort(byReach);
  return (
    <>
      <section aria-labelledby="outside-feedback" className="flex flex-col gap-2">
        <SectionLabel id="outside-feedback">{o.feedbackLabel}</SectionLabel>
        {summary.isPending ? (
          <Skeleton className="h-16 w-full rounded-xl" />
        ) : summary.isError ? (
          <ErrorNote error={summary.error} />
        ) : (
          <div className="flex flex-col gap-1 rounded-xl border bg-background p-4">
            <p className="text-sm">
              {o.feedback(summary.data.feedback_total - summary.data.themed, summary.data.feedback_total)}
            </p>
            <p className="text-sm text-muted-foreground">{o.feedbackHint}</p>
          </div>
        )}
      </section>
      <section aria-labelledby="outside-requests" className="flex flex-col gap-2">
        <div className="flex flex-col gap-1">
          <SectionLabel id="outside-requests">{o.requestsLabel}</SectionLabel>
          <p className="text-sm text-muted-foreground">{o.requestsHint}</p>
        </div>
        {requests.isPending ? (
          <Skeleton className="h-64 w-full rounded-xl" />
        ) : requests.isError ? (
          <ErrorNote error={requests.error} />
        ) : isolated && isolated.length > 0 ? (
          <RequestTable requests={isolated} joins={joins} t={t} />
        ) : (
          <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">
            {o.requestsEmpty}
          </p>
        )}
      </section>
    </>
  );
}
