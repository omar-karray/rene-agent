"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useLocale } from "@/components/locale";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import type { BugTriage } from "@/lib/product";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { SeverityBadge, TriageFacts } from "../_components/bug-triage";
import { useRequests } from "../_components/catalog";
import { ErrorNote } from "../_components/error-note";
import { NO_SCOPE } from "../_components/feedback-detail";
import { PanelLink } from "../_components/feedback-sheet";
import { Num, PageHeader } from "../_components/text";
import { OnUrlParam, replaceUrlParam } from "../_components/url-param";
import { IsolatedTag } from "./framework-tabs";
import { RankingTable, TITLE_LINK } from "./ranking-table";
import { useRanking } from "./use-ranking";

/** The page's two views, in `?tab=`: the ranking by default (no parameter), the bugs' triage apart. */
export type View = "classement" | "bugs";
const viewOf = (value: string | null): View => (value === "bugs" ? "bugs" : "classement");

/**
 * Priorisation (/priorisation, TU.7: « in what order? »): the order the requests are built or fixed in. Two tabs, the
 * choice in the address: « Classement » (ranking-table.tsx: the ranked requests, then the ones not ranked yet) and
 * « Bugs · triage » (the bugs the ranking never takes, by severity). Both stay mounted, so a lens or a trial capacity
 * survives a look at the bugs. A request no theme carries is tagged « signal isolé », from the catalogue the panel
 * already reads. Every title opens the request's side panel (`?request=`), ↗ there its page. Until TU.7 this was the
 * Demandes page; `/demandes?tab=…` redirects here (next.config.ts).
 */
export function PriorisationScreen() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const [view, setView] = useState<View>("classement");
  const ranking = useRanking(NO_SCOPE); // the tabs' counts: a lens or a capacity changes neither
  const triage = useQuery({ queryKey: ["triage"], queryFn: api.triage });
  const requests = useRequests();
  const isolated = useMemo(
    () => new Set((requests.data ?? []).filter((f) => f.theme_id === null).map((f) => f.id)),
    [requests.data],
  );

  const show = (next: View) => {
    setView(next);
    replaceUrlParam("tab", next === "classement" ? null : next);
  };

  return (
    <div className="flex flex-col gap-6">
      <OnUrlParam name="tab" onValue={(value) => setView(viewOf(value))} />
      <PageHeader title={t.screens.priorisation.title} subtitle={t.screens.priorisation.subtitle} />
      <Tabs value={view} onValueChange={(value) => show(viewOf(value))} className="gap-6">
        <TabsList variant="line" aria-label={t.ranking.tabs.label}>
          <TabsTrigger value="classement">
            {t.ranking.tabs.ranking}
            {ranking.data && <Num className="text-xs text-muted-foreground">{ranking.data.items.length}</Num>}
          </TabsTrigger>
          <TabsTrigger value="bugs">
            {t.ranking.tabs.bugs}
            {triage.data && <Num className="text-xs text-muted-foreground">{triage.data.length}</Num>}
          </TabsTrigger>
        </TabsList>
        <TabsContent value="classement" forceMount className="data-[state=inactive]:hidden">
          <RankingTable isolated={isolated} show={show} />
        </TabsContent>
        <TabsContent value="bugs" forceMount className="flex flex-col gap-4 data-[state=inactive]:hidden">
          <p className="text-sm text-muted-foreground">{t.ranking.excluded}</p>
          {triage.isPending ? (
            <Skeleton className="h-72 w-full rounded-xl" />
          ) : triage.isError ? (
            <ErrorNote error={triage.error} />
          ) : (
            <BugList bugs={triage.data} isolated={isolated} t={t} />
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}

/** The bugs in `GET /triage`'s order, most severe first, each with the facts of its severity and its reports. */
function BugList({
  bugs,
  isolated,
  t,
}: {
  bugs: BugTriage[];
  isolated: ReadonlySet<number>;
  t: Dictionary;
}) {
  if (bugs.length === 0) {
    return (
      <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">
        {t.ranking.excludedEmpty}
      </p>
    );
  }
  return (
    <ul className="flex flex-col divide-y rounded-xl border bg-background">
      {bugs.map((bug) => (
        <li key={bug.request_id} className="flex flex-col gap-1 p-4 text-sm">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <SeverityBadge bug={bug} t={t} />
            <PanelLink
              to={{ kind: "request", id: bug.request_id }}
              aria-label={t.objects.panel.openRequest(bug.title)}
              className={TITLE_LINK}
              lang="fr"
            >
              {bug.title}
            </PanelLink>
            {isolated.has(bug.request_id) && <IsolatedTag t={t} />}
          </div>
          <TriageFacts bug={bug} t={t} />
        </li>
      ))}
    </ul>
  );
}
